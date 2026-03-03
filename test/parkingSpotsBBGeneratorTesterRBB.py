import carla
import numpy as np
import cv2
import queue
import math
from gen_dataset.parkingSpotsBBGeneratorV2 import *
import os
from common.carlaUtils import *
import matplotlib.pyplot as plt
from common.datasetUtils import *


def main():
    root_folder=create_dataset_folders()
    output_img_dir = root_folder+"/images/rgb"
    label_path = root_folder+"/annotations/rgb-depth"

    client = carla.Client("localhost", 2000)
    client.set_timeout(10.0)
    world = client.get_world()
    world.unload_map_layer(carla.MapLayer.ParkedVehicles)

    blueprint_library = world.get_blueprint_library()

    all_bounding_boxes = getParkingSpotsBoundingBoxes(world, with_rotation=True,with_metrics=True)

    print("Parcheggi trovati:", len(all_bounding_boxes))

    # Spawn vehicle and camera
    vehicle=spawn_ego_vehicle(world)
    if vehicle is None:
            print("Errore spawn veicolo")
            return


    #RGB Camera
    camera_bp = blueprint_library.find('sensor.camera.rgb')
    camera_bp.set_attribute('image_size_x', '800')
    camera_bp.set_attribute('image_size_y', '600')
    camera_bp.set_attribute('fov', '90')
    camera_transform = carla.Transform(carla.Location(x=1.5, z=2.4))
    camera = world.spawn_actor(camera_bp, camera_transform, attach_to=vehicle)

    #Segmentation Camera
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

    control = carla.VehicleControl()
    control.gear=1
    debug_print=False

    try:
                
        #npc_vehicles = setup_npc_traffic(world,client ,blueprint_library, vehicle, num_vehicles=25)
        while True:
            world.tick()
            world_2_camera = np.array(camera.get_transform().get_inverse_matrix())
            image = image_queue.get()
            
            frame_id = image.frame
            image_filename = f"{frame_id:06d}.png"
            label_filename = f"{frame_id:06d}.txt"



            img = np.reshape(np.copy(image.raw_data), (image.height, image.width, 4))

            seg_image = seg_image_queue.get()

            seg_array_raw = np.frombuffer(seg_image.raw_data, dtype=np.uint8)
            raw_seg = np.reshape(seg_array_raw.copy(), (seg_image.height, seg_image.width, 4))

            seg_image.convert(carla.ColorConverter.CityScapesPalette)
            seg_image = np.reshape(np.copy(seg_image.raw_data), (seg_image.height, seg_image.width, 4))
            # Calcola matrice mondo->camera aggiornata
            
            annotations=[]
            semantic_mask =  np.zeros((image_h, image_w), dtype=np.uint8)
            for bbox, rotation,sizes in all_bounding_boxes:
                world.debug.draw_box(bbox, rotation, thickness=0.1, color=carla.Color(0,255,0), life_time=0.1)

                if bbox.location.distance(vehicle.get_transform().location) < 50:
                    forward_vec = vehicle.get_transform().get_forward_vector()
                    ray = bbox.location - vehicle.get_transform().location
                    
                    if(custom_dot_prod(forward_vec,ray)>1):
                                bbox.rotation=rotation
    
                                verts = [v for v in bbox.get_world_vertices(carla.Transform())]
                                p0,p2,p4,p6,externals = calculate_polygonal_bounding_box(bbox,camera,K,world_2_camera,image_w,image_h)

                                if(debug_print):
                                    text_position = (int(p0[0]), int(p0[1]) - 6)
                                    cv2.putText(img, "0", text_position, cv2.FONT_HERSHEY_SIMPLEX, fontScale=0.4, color=(255,255,255), thickness=1)
                                    cv2.circle(img, (int(p0[0])-1, int(p0[1])-1), radius=4, color=(255,0,0), thickness=-1)   
                                    
                                    text_position = (int(p2[0]), int(p2[1]) - 6)
                                    cv2.putText(img, "2", text_position, cv2.FONT_HERSHEY_SIMPLEX, fontScale=0.4, color=(255,255,255), thickness=1)
                                    cv2.circle(img, (int(p2[0])-1, int(p2[1])-1), radius=4, color=(0,0, 255), thickness=-1)   

                                    text_position = (int(p4[0]), int(p4[1]) - 6)
                                    cv2.putText(img, "4", text_position, cv2.FONT_HERSHEY_SIMPLEX, fontScale=0.4, color=(255,255,255), thickness=1)
                                    cv2.circle(img, (int(p4[0])-1, int(p4[1])-1), radius=4, color=(0,0, 255), thickness=-1)   

                                    text_position = (int(p6[0]), int(p6[1]) - 6)
                                    cv2.putText(img, "6", text_position, cv2.FONT_HERSHEY_SIMPLEX, fontScale=0.4, color=(255,255,255), thickness=1)
                                    cv2.circle(img, (int(p6[0])-1, int(p6[1])-1), radius=4, color=(0,0, 255), thickness=-1)  
                                    # Calcolo del centroide (media dei 4 punti)
                                    cx = int((p0[0] + p2[0] + p4[0] + p6[0]) / 4)
                                    cy = int((p0[1] + p2[1] + p4[1] + p6[1]) / 4)

                                    # Offset per centrare meglio il testo (opzionale)
                                    text = "Lunghezza: "+str(round(sizes[1], 2))
                                    font = cv2.FONT_HERSHEY_SIMPLEX
                                    font_scale = 0.4
                                    thickness = 1

                                    # Calcolo dimensioni del testo per centrarlo meglio
                                    (text_width, text_height), _ = cv2.getTextSize(text, font, font_scale, thickness)
                                    text_x = cx - text_width // 2
                                    text_y = cy + text_height // 2 -30

                                    # Disegna il testo al centro
                                    cv2.putText(img, text, (text_x, text_y), font, font_scale, (0, 255, 0), thickness, lineType=cv2.LINE_AA)

           
                                if(externals<=2):
                                        pts = np.array([p0, p2, p4,p6], dtype=np.int32)
                                        src_pts = order_points(pts)
           
                                        x, y, w, h = cv2.boundingRect(np.int32(src_pts))
                                        cropped = img[y:y+h, x:x+w]
                                        cropped_s = seg_image[y:y+h, x:x+w]
                                        
                                        occlusion = calulate_RBB_occlusion(src_pts,raw_seg)

                                        mask=calculate_RBB_mask(src_pts,cropped,x,y)
                                        pts_cordinates=get_pts_cordinates_string(src_pts)
                                        annotations.append(pts_cordinates)
                                        semantic_mask[y:y+h, x:x+w] = np.maximum(semantic_mask[y:y+h, x:x+w], mask)
                                        # Applichiamo la maschera: fuori dal poligono mettiamo a zero (nero)
                                        masked_img = cv2.bitwise_and(cropped, cropped, mask=mask)
                                        masked_seg = cv2.bitwise_and(cropped_s, cropped_s, mask=mask)
                                        if(masked_img is not None):
                                            cv2.imshow("Maschera strada", masked_img)
                                        if(masked_seg is not None):
                                            cv2.imshow("Maschera strada_seg", masked_seg)
                                
                                    
                                        #print(get_pts_cordinates_string(src_pts))
                                        

                                        if(debug_print):
                                            cv2.line(img, (int(p0[0]),int(p0[1])), (int(p2[0]),int(p2[1])), (255,0,0, 255), 1)
                                            cv2.line(img, (int(p4[0]),int(p4[1])), (int(p6[0]),int(p6[1])), (0,255,0, 255), 1)
                                            cv2.line(img, (int(p0[0]),int(p0[1])), (int(p4[0]),int(p4[1])), (0,0,255, 255), 1)
                                            cv2.line(img, (int(p2[0]),int(p2[1])), (int(p6[0]),int(p6[1])), (128,0,255,255), 1)
 


            # --- CONTROLLO MANUALE DA TASTIERA ---
            key = cv2.waitKey(1) & 0xFF
            if(key==ord('p')):
                debug_print=not debug_print
            control=control_vehicle(key,control)
            vehicle.apply_control(control)


            cv2.imshow("Camera view with parking shoulder bounding boxes", img)
            masked_seg = cv2.bitwise_and(seg_image, seg_image, mask=semantic_mask)
            cv2.imshow("Seg view with parking shoulder bounding boxes", masked_seg)
            #SALVATAGGIO
            cv2.imwrite(os.path.join(output_img_dir, image_filename), img)
            with open(os.path.join(label_path, label_filename), "w") as f:
                        f.write("\n".join(annotations))

           
            if key == ord('q'):
                break

    finally:
        camera.stop()
        camera.destroy()

        seg_camera.stop()
        seg_camera.destroy()

        vehicle.destroy()
                
        #for npc in npc_vehicles:
            #npc.destroy()
        cv2.destroyAllWindows()

        # Disabilita modalità sincrona per non bloccare il server CARLA
        settings.synchronous_mode = False
        settings.fixed_delta_seconds = None
        world.apply_settings(settings)



if __name__ == "__main__":
    main()
