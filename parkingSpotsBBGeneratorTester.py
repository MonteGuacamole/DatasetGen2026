import carla
import numpy as np
import cv2
import queue
import os
import matplotlib.pyplot as plt

import time

import random
from utils.logging import setup_logging,format_time,print_final_stats 
from utils.dataset import get_pts_cordinates_string, get_pts_coordinates, create_dataset_folders
from utils.vehicles import spawn_ego_vehicle, setup_npc_traffic, setup_ego_vehicle
from utils.sensors import SensorData
from utils.geometry import *
from utils.parking_spots import getParkingSpotsBoundingBoxes
from config import weatherPresets
import matplotlib.pyplot as plt
#Programma utile per testare i bounding box


def main():
    client = carla.Client("localhost", 2000)
    client.set_timeout(10.0)
    world = client.get_world()
    world.unload_map_layer(carla.MapLayer.ParkedVehicles)
    map = world.get_map()
    blueprint_library = world.get_blueprint_library()


      # Spawn vehicle and camera
    vehicle_bp = blueprint_library.filter('vehicle.tesla.model3')[0]
    spawn_points = map.get_spawn_points()
    vehicle = world.try_spawn_actor(vehicle_bp, spawn_points[0])
    if vehicle is None:
        print("Errore spawn veicolo")
        return

    # Niente autopilota
    # vehicle.set_autopilot(True)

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
    K = build_projection_matrix(camera_bp)
    control = carla.VehicleControl()
    control.gear=1
    debug_print=False
    

    

    try:
        all_bounding_boxes=[]  
        all_bounding_boxes = getParkingSpotsBoundingBoxes(world, with_rotation=True,with_metrics=True)
        for bbox,rotation,sizes in all_bounding_boxes:
            world.debug.draw_box(bbox, rotation, thickness=0.1, color=carla.Color(0,255,0), life_time=100)
        npc_vehicles = setup_npc_traffic(world,client ,blueprint_library, vehicle, num_vehicles=25)
        while True:
                    world.tick()
                    image = image_queue.get()
                    img = np.reshape(np.copy(image.raw_data), (image.height, image.width, 4))


                    seg_image = seg_image_queue.get()

                    raw_seg = np.reshape(np.copy(seg_image.raw_data), (seg_image.height, seg_image.width, 4))
                    seg_image.convert(carla.ColorConverter.CityScapesPalette)



                    # Ora i dati sono in formato RGB visibile
                    seg_img = np.reshape(np.copy(seg_image.raw_data), (seg_image.height, seg_image.width, 4))
                    seg_img = seg_img[:, :, :3]  # Rimuove canale alpha
                    # Calcola matrice mondo->camera aggiornata
                    world_2_camera = np.array(camera.get_transform().get_inverse_matrix())
                    for bbox, rotation,sizes in all_bounding_boxes:
                        world.debug.draw_box(bbox, rotation, thickness=0.1, color=carla.Color(0,255,0), life_time=0.1)
                        world.debug.draw_point(bbox.location, size=0.1, color=carla.Color(0,255,0), life_time=0.1)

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
                                        occluded = False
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
                                                    if(left):
                                                        p[0]=0
                                                    else:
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

                                        if(externals<=4 ):
                                            img_portion = raw_seg[int(y_min):int(y_max), int(x_min):int(x_max), 2]
                                           
                                            


                                            


                                            counts = np.bincount(img_portion.ravel())
                                            counts_dict = {i: c for i, c in enumerate(counts) if c > 0}
                                            veichles_pixel=counts_dict.get(14,0)#Pixel veicoli (da documentazione Carla, dovrebbe essere 10)
                                            
                                            print(counts_dict)


                                        

                                            portion_width = x_max-x_min
                                            portion_heigth = y_max-y_min
                                            portion_area = portion_width*portion_heigth
                                            occluded_percentage =veichles_pixel/portion_area

                                            if(occluded_percentage>0.5):

                                                occluded=True                       
                                           
                                            cx = int((x_max+x_min) /2)
                                            cy = int((y_max+y_min) / 2)

                                            # Offset per centrare meglio il testo (opzionale)
                                            text = "Percentuale: "+str(round(occluded_percentage, 4))
                                            font = cv2.FONT_HERSHEY_SIMPLEX
                                            font_scale = 0.4
                                            thickness = 1

                                            # Calcolo dimensioni del testo per centrarlo meglio
                                            (text_width, text_height), _ = cv2.getTextSize(text, font, font_scale, thickness)
                                            text_x = cx - text_width // 2
                                            text_y = cy + text_height // 2 -30

                                            vehicle_mask = img_portion == 14


                                            # Mask per pixel più lontani

                                            
    
                                            cv2.rectangle(img, (int(x_min), int(y_min)), (int(x_max), int(y_max)), (0, 255*occluded, 255), 1)

                                            # Disegna il testo al centro
                                            cv2.putText(img, text, (text_x, text_y), font, font_scale, (0, 255, 0), thickness, lineType=cv2.LINE_AA)
                                            #cv2.putText(img, str(dist_from_center), (text_x, text_y-60), font, font_scale, (0, 255, 0), thickness, lineType=cv2.LINE_AA)



                    # --- CONTROLLO MANUALE DA TASTIERA ---
                    key = cv2.waitKey(1) & 0xFF
                    if(key==ord('p')):
                        debug_print=not debug_print
                    if key == ord('w'):  # Accelerazione
                        control.brake = 0
                        control.throttle =0.4
                    elif key == ord('s'):  # Freno
                        control.brake = 1.0
                        print("Freno")
                    if key == ord('a'):  # Sterza a sinistra
                        control.steer -= 0.1
                    elif key == ord('d'):  # Sterza a destra
                        control.steer += 0.1
                    if key == ord(' '):  # Freno a mano
                        control.hand_brake = True
                    else:
                        control.hand_brake = False


                    vehicle.apply_control(control)
                    cv2.imshow("Camera view with parking shoulder bounding boxes", img)
                    cv2.imshow("Semantic Segmentation View", seg_img)
                    
                    if key == ord('q'):
                        break

    finally:
        camera.stop()
        camera.destroy()
        seg_camera.stop()
        seg_camera.destroy()

        
        for npc in npc_vehicles:
            npc.destroy()

        vehicle.destroy()
        cv2.destroyAllWindows()

        # Disabilita modalità sincrona per non bloccare il server CARLA
        settings.synchronous_mode = False
        settings.fixed_delta_seconds = None
        world.apply_settings(settings)



if __name__ == "__main__":
    main()
