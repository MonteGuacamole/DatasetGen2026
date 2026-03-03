import carla
import numpy as np
import cv2
import queue
from math import radians, cos, sin
import os
from gen_dataset.parkingSpotsBBGeneratorV2 import getParkingSpotsBoundingBoxes
import time
import common.weatherPresets as weatherPresets
import random
#Basato su ParkingSpotBBGenerator versione 2 
#Bounding Box allineati agli assi
#Proiezione punti basata su GeneratorV3 (controllo occlusione parziale)
#IMPORTANTE PRIMA DI ESGUIRE LANCIARE "setupWorld" per posizionare le auto sui parcheggi


def custom_dot_prod(vec1,vec2):
     dot = 0
     dot = vec1.x*vec2.x+vec1.y*vec2.y+vec1.z*vec2.z
     return dot
def build_projection_matrix(w, h, fov):
    focal = w / (2.0 * np.tan(fov * np.pi / 360.0))
    K = np.identity(3)
    K[0, 0] = K[1, 1] = focal
    K[0, 2] = w / 2.0
    K[1, 2] = h / 2.0
    return K

def get_image_point(loc, K, w2c):
        # Calculate 2D projection of 3D coordinate

        # Format the input coordinate (loc is a carla.Position object)
        point = np.array([loc.x, loc.y, loc.z, 1])
        # transform to camera coordinates
        point_camera = np.dot(w2c, point)

        # New we must change from UE4's coordinate system to an "standard"
        # (x, y ,z) -> (y, -z, x)
        # and we remove the fourth componebonent also
        point_camera = [point_camera[1], -point_camera[2], point_camera[0]]

        # now project 3D->2D using the camera matrix
        point_img = np.dot(K, point_camera)
        # normalize
        point_img[0] /= point_img[2]
        point_img[1] /= point_img[2]

        return point_img[0:2]
def is_outside_frame(p, image_w, image_h):
    x, y = p
    return x < 0 or x >= image_w or y < 0 or y >= image_h


def setup_npc_traffic(world,client,blueprint_library, ego_vehicle, num_vehicles=20):
    tm = client.get_trafficmanager()
    tm.set_synchronous_mode(True)
    tm.set_random_device_seed(random.randint(0,255))
    traffic_vehicles = []
    spawn_points = world.get_map().get_spawn_points()
    np.random.shuffle(spawn_points)

    for i in range(num_vehicles):
        if i >= len(spawn_points):
            break
        bp = np.random.choice(blueprint_library.filter('vehicle.*'))
        npc = world.try_spawn_actor(bp, spawn_points[i])
        if npc is not None:
            npc.set_autopilot(True, tm.get_port())
            tm.update_vehicle_lights(npc, True) #Solo con carla 0.9.15 o superiore
            traffic_vehicles.append(npc)

    # Configura anche il veicolo ego in modo più "casuale"
    ego_vehicle.set_autopilot(True, tm.get_port())
    tm.random_left_lanechange_percentage(ego_vehicle,0.2)#Solo con carla 0.9.15 o superiore
    tm.random_right_lanechange_percentage(ego_vehicle,0.2)#Solo con carla 0.9.15 o superiore

    tm.auto_lane_change(ego_vehicle, True)

    print(f"{len(traffic_vehicles)} NPC vehicles spawned.")
    return traffic_vehicles





def main():
    # Directory output (una sola volta, fuori dal ciclo)
    output_img_dir = "dataset/images/train"
    output_lbl_dir = "dataset/labels/train"
    os.makedirs(output_img_dir, exist_ok=True)
    os.makedirs(output_lbl_dir, exist_ok=True)
    client = carla.Client("localhost", 2000)
    client.set_timeout(10.0)
    world = client.get_world()
    world.unload_map_layer(carla.MapLayer.ParkedVehicles)
    map = world.get_map()
    blueprint_library = world.get_blueprint_library()

    edges = [[0,1], [1,3], [3,2], [2,0], [0,4], [4,5], [5,1], [5,7], [7,6], [6,4], [6,2], [7,3]]

    all_bounding_boxes = []

    all_bounding_boxes = getParkingSpotsBoundingBoxes(world, with_rotation=True,with_metrics=True)


    # Spawn vehicle and camera
    print("Parcheggi trovati:",len(all_bounding_boxes))
      # Spawn vehicle and camera
    vehicle_bp = blueprint_library.filter('vehicle.tesla.model3')[0]
    spawn_points = map.get_spawn_points()
    vehicle = world.try_spawn_actor(vehicle_bp, spawn_points[random.randint(0,len(spawn_points)-1)])
    if vehicle is None:
        print("Errore spawn veicolo")
        return
    npc_vehicles = setup_npc_traffic(world,client ,blueprint_library, vehicle, num_vehicles=25)


    camera_bp = blueprint_library.find('sensor.camera.rgb')
    camera_bp.set_attribute('image_size_x', '800')
    camera_bp.set_attribute('image_size_y', '600')
    camera_bp.set_attribute('fov', '90')
    camera_transform = carla.Transform(carla.Location(x=1.5, z=2.4))
    camera = world.spawn_actor(camera_bp, camera_transform, attach_to=vehicle)

    #Camera segmentazione
    seg_camera_bp = blueprint_library.find('sensor.camera.semantic_segmentation')
    seg_camera_bp.set_attribute('image_size_x', '800')
    seg_camera_bp.set_attribute('image_size_y', '600')
    seg_camera_bp.set_attribute('fov', '90')
    seg_camera = world.spawn_actor(seg_camera_bp, camera_transform, attach_to=vehicle)

    # Imposta modalità sincrona per avere frame precisi
    settings = world.get_settings()
    settings.synchronous_mode = True
    settings.fixed_delta_seconds = 0.05
    world.apply_settings(settings)

    image_queue = queue.Queue()
    camera.listen(image_queue.put)

    # Coda per immagini di segmentazione
    seg_image_queue = queue.Queue()
    seg_camera.listen(seg_image_queue.put)

    image_w = camera_bp.get_attribute("image_size_x").as_int()
    image_h = camera_bp.get_attribute("image_size_y").as_int()
    
    fov = camera_bp.get_attribute("fov").as_float()
    K = build_projection_matrix(image_w, image_h, fov)

    world.set_weather(weatherPresets.SunnyClear)
    debug_print=False
    frame_skip = 10  # Salva 1 immagine ogni 10 frame
    frame_counter = 0
    start_time = time.time()
    weathers = [weatherPresets.SunnyClear,weatherPresets.NightClear,weatherPresets.FoggyDawn,weatherPresets.HeavyRainFoggy,weatherPresets.Rainy]
    changes=1
    stuck_counter=0
    try:
        while True:
            world.tick()
            
            current_time = time.time()
            elapsed_time = current_time - start_time
            
            if(elapsed_time>60*changes):
                world.set_weather(weathers[random.randint(0,len(weathers)-1)])# Cambio tempo a caso ogni 60 secondi
                changes+=1



            image = image_queue.get()
            img = np.reshape(np.copy(image.raw_data), (image.height, image.width, 4))



            seg_image = seg_image_queue.get()
            raw_seg = np.reshape(np.copy(seg_image.raw_data), (seg_image.height, seg_image.width, 4))
            seg_image.convert(carla.ColorConverter.CityScapesPalette)



            # Calcola matrice mondo->camera aggiornata
            world_2_camera = np.array(camera.get_transform().get_inverse_matrix())
            frame_id = image.frame
            image_filename = f"{frame_id:06d}.png"
            label_filename = f"{frame_id:06d}.txt"
            label_path = os.path.join(output_lbl_dir, label_filename)

            label_lines = []  # A
            frame_counter += 1
            if frame_counter % frame_skip == 0:
                for bbox, rotation,sizes in all_bounding_boxes:
                    #world.debug.draw_box(bbox, rotation, thickness=0.1, color=carla.Color(0,255,0), life_time=0.1)


                    if bbox.location.distance(vehicle.get_transform().location) < 50:
                        forward_vec = vehicle.get_transform().get_forward_vector()
                        ray = bbox.location - vehicle.get_transform().location
                    
                        if(custom_dot_prod(forward_vec,ray)>1):
                                    bbox.rotation=rotation
                                    
                                    #print(bbox.rotation)
                                    verts = [v for v in bbox.get_world_vertices(carla.Transform())]
                                    x_max = -10000
                                    x_min = image_w
                                    y_max = -10000
                                    y_min = image_h
                                    externals=0
                                    for vert in verts:
                                        is_external=False
                                        ignore=False
                                        left=False
                                        right=False
                                        forward_vec = camera.get_transform().get_forward_vector()
                                        right_vec = camera.get_transform().get_right_vector()
                                        ray = vert - camera.get_transform().location

                                        dot = custom_dot_prod(forward_vec, ray)
                                        side = custom_dot_prod(right_vec, ray)


                                        p = get_image_point(vert, K, world_2_camera)

                                        point_is_outside=is_outside_frame(p, image_w, image_h)
                                        if dot < 0:
                                            if side > 0:
                                                if(debug_print):
                                                    print("Il punto è dietro a destra")
                                                right=True
                                            else:
                                                if(debug_print):
                                                    print("Il punto è dietro a sinistra")     
                                                left=True   
                                        if point_is_outside:
                                            is_external=True
                                        
                                            if(debug_print):

                                                print("FUORI########################")
                                                                                                                                                
                                            
                                                print(p)
    
                                        
                                            externals+=1
                                    

                        
                                            adj=0
                                            #AGGIUSTA W
                                            if(p[0]>image_w):
                                                adj+=1
                                                p[0]=image_w-1
                                            if(p[0]<0):
                                                adj+=1
                                                if(right):
                                                    p[0]=image_w-1
                                                else:
                                                    p[0]=1


                                            #AGGIUSTA H
                                            if(p[1]>image_h):
                                                adj+=1
                                                p[1]=image_h-1
                                            if(p[1]<0):
                                                adj+=1
                                                if(right):
                                                    p[1]=image_h-1
                                                else:
                                                    p[1]=1
                                            if(right or left):
                                                p[1]=image_h-1
                                                    
                                            if(debug_print):

                                                
                                                print("Corretto: ",p)
                                                print("##############################")
                                        
                                        if not point_is_outside and (right or left):
                                            is_external=True
                                            if(debug_print):
                                                print("Il punto viene proiettato dentro ma in realta si trova fuori")
                                            p[1]=image_h-1
                                            if(right):
                                                p[0]=image_w-1
                                            else:
                                                p[0]=1
                                        
                                        if(debug_print):

                                            cv2.circle(img, (int(p[0]), int(p[1])), radius=4, color=(255*is_external, 0, 255), thickness=-1)   
                                        # Find the rightmost vertex
                                        if p[0] > x_max:
                                            x_max = p[0]
                                        # Find the leftmost vertex
                                        if p[0] < x_min:
                                            x_min = p[0]
                                        # Find the highest vertex
                                        if p[1] > y_max:
                                            y_max = p[1]
                                        # Find the lowest  vertex
                                        if p[1] < y_min:
                                            y_min = p[1]
                                  
                                    
                                 
                                    """if(debug_print):
                                        print((int(x_min),int(y_min)), (int(x_max),int(y_min)))
                                        print(int(x_min),int(y_max)), (int(x_max),int(y_max))"""

                                    if(externals<=4):

                                        # Aggiungi dati in formato YOLO
                                        img_portion = raw_seg[int(y_min):int(y_max), int(x_min):int(x_max), 2]
                                            
                                        counts = np.bincount(img_portion.ravel())
                                        counts_dict = {i: c for i, c in enumerate(counts) if c > 0}
                                        veichles_pixel=counts_dict.get(14,0)#Pixel veicoli (da documentazione Carla)
                                        occluded=False
                                        
                                        portion_width = x_max-x_min
                                        portion_heigth = y_max-y_min
                                        portion_area = portion_width*portion_heigth
                                        occluded_percentage =veichles_pixel/portion_area
                                        if(occluded_percentage>0.5):

                                            occluded=True
                                        if(not occluded):
                                            #cv2.rectangle(img, (int(x_min), int(y_min)), (int(x_max), int(y_max)), (0, 0, 255), 1) Utlie solo per DEBUG commentare in fase di generazione
                                            x_center = ((x_min + x_max) / 2.0) / image_w
                                            y_center = ((y_min + y_max) / 2.0) / image_h
                                            width = (x_max - x_min) / image_w
                                            height = (y_max - y_min) / image_h
                                            class_id = 0  # Shoulder lane
                                            label_lines.append(f"{class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}")
                if label_lines:
                    cv2.imwrite(os.path.join(output_img_dir, image_filename), img)
                    with open(label_path, "w") as f:
                        f.write("\n".join(label_lines))
            # --- CONTROLLO MANUALE DA TASTIERA ---
            key = cv2.waitKey(1) & 0xFF
            
            cv2.imshow("Camera view with parking shoulder bounding boxes", img)
            if key == ord('q'):
                break

    finally:
        camera.stop()
        camera.destroy()

        seg_camera.stop()
        seg_camera.destroy()
        vehicle.destroy()

        cv2.destroyAllWindows()

        # Disabilita modalità sincrona per non bloccare il server CARLA
        settings.synchronous_mode = False
        settings.fixed_delta_seconds = None
        world.apply_settings(settings)



if __name__ == "__main__":
    main()
