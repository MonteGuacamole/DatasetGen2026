# Generates a dataset of polygonal parking spot annotations in CARLA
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
# PARAMETRI VARI
FRAME_SKIP = 15
TIME_BETWEEN_WEATHER_CHANGE = 60





def main():
    # Setup logging
    logger = setup_logging()
    logger.info("=== AVVIO GENERAZIONE DATASET CARLA ===")
    
    # SETUP CARTELLE DATASET
    root_folder = create_dataset_folders()
    output_img_dir = root_folder + "/images/rgb"
    label_path = root_folder + "/annotations/rgb-depth"
    
    logger.info(f"Dataset verrà salvato in: {root_folder}")
    
    # SETUP MONDO
    carla_host = os.getenv('CARLA_HOST', 'localhost')
    logger.info(f"Connessione al server CARLA su {carla_host}...")
    
    try:
        client = carla.Client(carla_host, 2000)
        client.set_timeout(10.0)
        world = client.get_world()
        world.unload_map_layer(carla.MapLayer.ParkedVehicles)
        logger.info("Connesso al mondo CARLA con successo")
    except Exception as e:
        logger.error(f"Errore connessione CARLA: {e}")
        return

    # CONFIGURAZIONE SINCRONIZZAZIONE
    original_settings = world.get_settings()
    settings = world.get_settings()
    settings.synchronous_mode = True
    settings.fixed_delta_seconds = 0.05  # 20 FPS fissi

    world.apply_settings(settings)
    logger.info("Modalità sincrona attivata (20 FPS)")

    # TROVO PARCHEGGI
    logger.info("Ricerca posti di parcheggio in corso...")
    all_bounding_boxes = getParkingSpotsBoundingBoxes(world, with_rotation=True, with_metrics=True)
    logger.info(f"Trovati {len(all_bounding_boxes)} posti di parcheggio")

    # Spawn vehicle and camera
    logger.info("Spawn del veicolo ego...")
    vehicle = spawn_ego_vehicle(world)
    if vehicle is None:
        logger.error("Errore durante spawn del veicolo")
        return
    logger.info("Veicolo ego spawned con successo")

    # SETUP SENSORI CON SINCRONIZZAZIONE
    logger.info("Configurazione sensori (RGB + Segmentazione)...")
    blueprint_library = world.get_blueprint_library()
    
    # RGB Camera
    camera_bp = blueprint_library.find('sensor.camera.rgb')
    camera_bp.set_attribute('image_size_x', '800')
    camera_bp.set_attribute('image_size_y', '600')
    camera_bp.set_attribute('fov', '90')
    camera_bp.set_attribute('sensor_tick', '0.05')
    camera_transform = carla.Transform(carla.Location(x=1.5, z=2.4))
    camera = world.spawn_actor(camera_bp, camera_transform, attach_to=vehicle)

    # Segmentation Camera
    seg_camera_bp = blueprint_library.find('sensor.camera.semantic_segmentation')
    seg_camera_bp.set_attribute('image_size_x', '800')
    seg_camera_bp.set_attribute('image_size_y', '600')
    seg_camera_bp.set_attribute('fov', '90')
    seg_camera_bp.set_attribute('sensor_tick', '0.05')
    seg_camera = world.spawn_actor(seg_camera_bp, camera_transform, attach_to=vehicle)
    logger.info("Sensori configurati e attivi")

    # STRUTTURE DATI PER SINCRONIZZAZIONE
    sensor_data = SensorData(vehicle=vehicle,camera=camera)

    # Registra i callback
    camera.listen(sensor_data.process_rgb_image)
    seg_camera.listen(sensor_data.process_seg_image)

    K,image_w,image_h = build_projection_matrix(camera_bp)

    debug_print = True
    setup_ego_vehicle(client, vehicle)
    logger.info("Autopilota attivato")

    # GESTIONE METEO E CATTURA FRAME
    frame_counter = 0
    saved_frames = 0
    total_annotations = 0
    parking_spots_detected = 0
    start_time = time.time()
    last_log_time = start_time
    
    weathers = [
        weatherPresets.SunnyClear, 
        weatherPresets.NightClear, 
        weatherPresets.FoggyDawn, 
        weatherPresets.HeavyRainFoggy, 
        weatherPresets.Rainy
    ]
    
    weather_names = {
        weatherPresets.SunnyClear: "Soleggiato",
        weatherPresets.NightClear: "Notte serena", 
        weatherPresets.FoggyDawn: "Alba nebbiosa",
        weatherPresets.HeavyRainFoggy: "Pioggia forte",
        weatherPresets.Rainy: "Piovoso"
    }
    
    current_weather = "Soleggiato"
    changes = 1
    last_processed_frame = -1

    try:
        logger.info("Configurazione traffico NPC...")
        npc_vehicles = setup_npc_traffic(world, client, blueprint_library, vehicle, num_vehicles=30)
        logger.info(f"Attivati {len(npc_vehicles)} veicoli NPC")
        
        logger.info("=== INIZIO GENERAZIONE DATASET ===")
        logger.info("Comandi: 'p' = debug visivo, 'q' = termina")
        
        while True:
            world.tick()
            
            if (sensor_data.frame is not None and 
                sensor_data.image is not None and 
                sensor_data.seg_image is not None and
                sensor_data.frame != last_processed_frame):
                
                last_processed_frame = sensor_data.frame
                
                # AGGIORNAMENTO METEO
                current_time = time.time()
                elapsed_time = current_time - start_time
                
                if elapsed_time > TIME_BETWEEN_WEATHER_CHANGE * changes:
                    new_weather = weathers[random.randint(0, len(weathers) - 1)]
                    world.set_weather(new_weather)
                    current_weather = weather_names.get(new_weather, "Sconosciuto")
                    logger.info(f"Meteo cambiato: {current_weather}")
                    changes += 1
                
                frame_counter += 1
                
                # PROCESSING IMMAGINI
                world_2_camera = np.array(sensor_data.camera_transform.get_inverse_matrix())
                
                image_filename = f"{sensor_data.frame:06d}.png"
                label_filename = f"{sensor_data.frame:06d}.txt"

                img = np.reshape(np.copy(sensor_data.image.raw_data), 
                               (sensor_data.image.height, sensor_data.image.width, 4))

                seg_array_raw = np.frombuffer(sensor_data.seg_image.raw_data, dtype=np.uint8)
                raw_seg = np.reshape(seg_array_raw.copy(), 
                                   (sensor_data.seg_image.height, sensor_data.seg_image.width, 4))

                sensor_data.seg_image.convert(carla.ColorConverter.CityScapesPalette)
                seg_image = np.reshape(np.copy(sensor_data.seg_image.raw_data), 
                                     (sensor_data.seg_image.height, sensor_data.seg_image.width, 4))

                annotations = []
                semantic_mask = np.zeros((image_h, image_w), dtype=np.uint8)
                current_frame_parking_spots = 0

                # PROCESSING DEI BOUNDING BOX
                for bbox, rotation, sizes in all_bounding_boxes:
                    if bbox.location.distance(sensor_data.vehicle_transform.location) < 50:
                        forward_vec = sensor_data.vehicle_transform.get_forward_vector()
                        ray = bbox.location - sensor_data.vehicle_transform.location
                        
                        if custom_dot_prod(forward_vec, ray) > 1:
                            bbox.rotation = rotation
                            
                            p0, p2, p4, p6, externals = calculate_polygonal_bounding_box(
                                bbox, camera, K, world_2_camera, image_w, image_h)

                            if externals <= 2:
                                pts = np.array([p0, p2, p4, p6], dtype=np.int32)
                                src_pts = order_points(pts)
                                
                                x, y, w, h = cv2.boundingRect(np.int32(src_pts))
                                cropped = img[y:y+h, x:x+w]
                                cropped_s = seg_image[y:y+h, x:x+w]
                                
                                occlusion = calulate_RBB_occlusion(src_pts, raw_seg)
                                mask = calculate_RBB_mask(src_pts, cropped, x, y)
                                masked_seg = cv2.bitwise_and(cropped_s, cropped_s, mask=mask)

                                if occlusion < 0.6:
                                    pts_cordinates = get_pts_cordinates_string(src_pts)
                                    annotations.append(pts_cordinates)
                                    current_frame_parking_spots += 1
                                    semantic_mask[y:y+h, x:x+w] = np.maximum(
                                        semantic_mask[y:y+h, x:x+w], mask)

                                    if debug_print:
                                        cv2.line(img, (int(p0[0]),int(p0[1])), (int(p2[0]),int(p2[1])), (255,0,0, 255), 1)
                                        cv2.line(img, (int(p4[0]),int(p4[1])), (int(p6[0]),int(p6[1])), (0,255,0, 255), 1)
                                        cv2.line(img, (int(p0[0]),int(p0[1])), (int(p4[0]),int(p4[1])), (0,0,255, 255), 1)
                                        cv2.line(img, (int(p2[0]),int(p2[1])), (int(p6[0]),int(p6[1])), (128,0,255,255), 1)

                parking_spots_detected += current_frame_parking_spots
                total_annotations += len(annotations)

                # LOG PERIODICO (ogni 15 secondi)
                if current_time - last_log_time >= 15.0:
                    elapsed_formatted = format_time(elapsed_time)
                    fps = frame_counter / elapsed_time if elapsed_time > 0 else 0
                    avg_parking_per_frame = parking_spots_detected / frame_counter if frame_counter > 0 else 0
                    
                    logger.info(
                        f"PROGRESSO - Frame: {frame_counter:6d} | Salvati: {saved_frames:4d} | "
                        f"Parcheggi frame corrente: {current_frame_parking_spots:2d} | "
                        f"FPS: {fps:5.1f} | Tempo: {elapsed_formatted} | "
                        f"Meteo: {current_weather}"
                    )
                    
                    # Log statistiche dettagliate
                    if saved_frames > 0:
                        avg_annotations_per_saved = total_annotations / saved_frames
                        logger.debug(
                            f"STATISTICHE - Media annotazioni per frame salvato: {avg_annotations_per_saved:.2f} | "
                            f"Media parcheggi per frame: {avg_parking_per_frame:.2f}"
                        )
                    
                    last_log_time = current_time

                # CONTROLLO TASTIERA
                key = cv2.waitKey(1) & 0xFF
                if key == ord('p'):
                    debug_print = not debug_print
                    status = "ATTIVATO" if debug_print else "DISATTIVATO"
                    logger.info(f"Debug visivo {status}")

                if debug_print:
                    cv2.imshow("Camera view with parking shoulder bounding boxes", img)
                    masked_seg = cv2.bitwise_and(seg_image, seg_image, mask=semantic_mask)
                    cv2.imshow("Seg view with parking shoulder bounding boxes", masked_seg)
                
                # SALVATAGGIO
                if frame_counter % FRAME_SKIP == 0:
                    logger.info(f"Salvataggio immagini in {output_img_dir}")  # dovrebbe essere qualcosa tipo /app/output/images/rgb
                    try:
                        cv2.imwrite(os.path.join(output_img_dir, image_filename), img)
                        with open(os.path.join(label_path, label_filename), "w") as f:
                            f.write("\n".join(annotations))
                        saved_frames += 1
                        
                        # Log ogni 25 frame salvati
                        if saved_frames % 25 == 0:
                            logger.info(
                                f"SALVATAGGIO - Frame #{saved_frames}: {image_filename} "
                                f"({len(annotations)} annotazioni)"
                            )
                            
                    except Exception as e:
                        logger.error(f"Errore salvataggio frame {image_filename}: {e}")

                if key == ord('q'):
                    logger.info("Terminazione richiesta dall'utente")
                    break

    except KeyboardInterrupt:
        logger.warning("Interruzione da tastiera (Ctrl+C)")
    except Exception as e:
        logger.error(f"Errore durante l'esecuzione: {e}", exc_info=True)
    finally:
        # STATISTICHE FINALI
        final_time = time.time()
        total_elapsed = final_time - start_time
        total_elapsed_formatted = format_time(total_elapsed)
        avg_fps = frame_counter / total_elapsed if total_elapsed > 0 else 0
        avg_annotations = total_annotations / saved_frames if saved_frames > 0 else 0
        
        print_final_stats(logger, root_folder, frame_counter, saved_frames, total_annotations, parking_spots_detected, total_elapsed_formatted, avg_fps, avg_annotations)
        
        # CLEANUP
        logger.info("Avvio pulizia risorse...")
        try:
            camera.stop()
            camera.destroy()
            seg_camera.stop()
            seg_camera.destroy()
            vehicle.destroy()
            for npc in npc_vehicles:
                npc.destroy()
            cv2.destroyAllWindows()
            
            # Ripristina le impostazioni originali
            settings.synchronous_mode = False
            settings.fixed_delta_seconds = None
            world.apply_settings(settings)
            logger.info("Pulizia risorse completata con successo")
            
        except Exception as e:
            logger.error(f"Errore durante pulizia risorse: {e}")
        
        logger.info("=== FINE GENERAZIONE DATASET ===")



if __name__ == "__main__":
    main()