import numpy as np
import carla 


import logging

def setup_npc_traffic(world,client,blueprint_library, ego_vehicle, num_vehicles=20):
    tm = client.get_trafficmanager()
    tm.set_synchronous_mode(True)
    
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
            tm.ignore_lights_percentage(npc, 100.0)  # NPC ignorano tutti i semafori
            tm.ignore_signs_percentage(npc, 100.0)   # NPC ignorano tutti i segnali
            traffic_vehicles.append(npc)


    print(f"{len(traffic_vehicles)} NPC vehicles spawned.")
    return traffic_vehicles

def spawn_ego_vehicle(world, model='vehicle.tesla.model3'):
    map = world.get_map()
    blueprint_library = world.get_blueprint_library()
    vehicles = blueprint_library.filter(model)
    if not vehicles:
        logging.error(f"Blueprint per modello '{model}' non trovato")
        return None
    vehicle_bp = vehicles[0]

    spawn_points = map.get_spawn_points()
    logging.info(f"Trovati {len(spawn_points)} spawn points")

    for i, spawn_point in enumerate(spawn_points):
        logging.info(f"Provo spawn ego vehicle in spawn point #{i}: {spawn_point.location}")
        vehicle = world.try_spawn_actor(vehicle_bp, spawn_point)
        if vehicle is not None:
            logging.info(f"Veicolo ego spawnato con successo al punto #{i}, ID: {vehicle.id}")
            return vehicle
        else:
            logging.warning(f"Spawn fallito al punto #{i}")

    logging.error("Nessun spawn point disponibile per il veicolo ego")
    return None

def setup_ego_vehicle(client, ego_vehicle):
    tm = client.get_trafficmanager()
    tm.ignore_lights_percentage(ego_vehicle, 100.0) # ignora tutti i semafori
    tm.ignore_signs_percentage(ego_vehicle, 100.0)  # ignora tutti i segnali
    ego_vehicle.set_autopilot(True, tm.get_port())
    """try:
        version = tuple(map(int, carla.__version__.split(".")))
        if version >= (0, 9, 15):
            tm.random_left_lanechange_percentage(ego_vehicle, 0.2)
            tm.random_right_lanechange_percentage(ego_vehicle, 0.2)
    except AttributeError:
        logging.warning("⚠️  Versione di CARLA non rilevabile. Comandi lanechange non applicati.")
    except Exception as e:
        logging.warning(f"⚠️  Errore nel controllo versione CARLA: {e}")
    finally:
        tm.auto_lane_change(ego_vehicle, True)"""
def control_vehicle(key,control):
    if key == ord('w'):  # Accelerazione
        control.brake = 0
        control.throttle = 0.4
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
    return control