import carla
import random
import json
import os


def explore_adjacent_lanes(wp, all_wps, depth=0, max_depth=3):
    if depth >= max_depth:
        return
    left_wp = wp.get_left_lane()
    if left_wp and left_wp not in all_wps:
        all_wps.add(left_wp)
        explore_adjacent_lanes(left_wp, all_wps, depth + 1, max_depth)
    right_wp = wp.get_right_lane()
    if right_wp and right_wp not in all_wps:
        all_wps.add(right_wp)
        explore_adjacent_lanes(right_wp, all_wps, depth + 1, max_depth)

def save_vehicle_ids(filename, vehicle_ids):
    with open(filename, 'w') as f:
        json.dump(list(vehicle_ids), f)
    print(f"Saved {len(vehicle_ids)} vehicle IDs to {filename}")

def main():
    carla_host = os.getenv('CARLA_HOST', 'localhost')
    print("Connecting to CARLA server at", carla_host)
    client = carla.Client(carla_host, 2000)
    client.set_timeout(10.0)
    #world = client.load_world('Town12_Opt')
    world = client.get_world()

    bp_lib = world.get_blueprint_library()

    map = world.get_map()
    driving_wps = map.generate_waypoints(1.0)  # waypoints ogni metro

    all_wps = set(driving_wps)
    for wp in driving_wps:
        explore_adjacent_lanes(wp, all_wps)

    lane_type_target = carla.LaneType.Shoulder
    filtered_wps = [wp for wp in all_wps if wp.lane_type == lane_type_target and not wp.is_junction]

    my_vehicles = set()
    spawned = 0
    max_vehicles = 80  # quanti spawnare
    max_tries = 1000

    while spawned < max_vehicles and filtered_wps and max_tries > 0:
        max_tries -= 1
        spawn_wp = random.choice(filtered_wps)
        filtered_wps.remove(spawn_wp)
        spawn_transform = spawn_wp.transform

        vehicle_bp = random.choice(bp_lib.filter('vehicle.*'))
        # evita moto
        while vehicle_bp.get_attribute('number_of_wheels').as_int() == 2:
            vehicle_bp = random.choice(bp_lib.filter('vehicle.*'))
        if(spawn_wp.lane_width>=1.5):
            new_vehicle = world.try_spawn_actor(vehicle_bp, spawn_transform)
            if new_vehicle:
                my_vehicles.add(new_vehicle.id)
                spawned += 1
                print(f"Spawned vehicle #{spawned} on lane {spawn_wp.lane_type.name}")

    save_vehicle_ids('spawned_shoulder_vehicles.json', my_vehicles)

if __name__ == "__main__":
    main()
    #with open("/app/shared_sync/ready.flag", "w") as f:
    #    f.write("ready")
    import os
    os.makedirs("shared_sync", exist_ok=True)
    with open("shared_sync/ready.flag", "w") as f:
        f.write("ready")
