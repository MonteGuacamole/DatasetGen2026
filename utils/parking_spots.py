import carla
import numpy as  np 
from utils.geometry import offset_location
from utils.xodr_map import parse_xodr_from_string
MAX_LATERAL_DEPTH = 10
def getShoulderLanes(map):
    return map.generate_waypoints(0.2)
def find_shoulder_lane(start_wp, direction='right'):
    current_wp = start_wp
    for _ in range(MAX_LATERAL_DEPTH):
        current_wp = current_wp.get_right_lane() if direction=='right' else current_wp.get_left_lane()
        if current_wp is None:
            break
        if current_wp.lane_type == carla.LaneType.Shoulder:
            return current_wp
    return None

def calculate_bounding_box_points(start_wp,end_wp,world):
    
        loc1 = start_wp.transform.location
        loc2 = end_wp.transform.location
        w = start_wp.lane_width * 0.5

        r1 = start_wp.transform.get_right_vector()
        r2 = end_wp.transform.get_right_vector()
        right_avg = carla.Vector3D(
            (r1.x + r2.x) * 0.5,
            (r1.y + r2.y) * 0.5,
            (r1.z + r2.z) * 0.5
        )

        norm = (right_avg.x**2 + right_avg.y**2 + right_avg.z**2)**0.5
        if norm > 0:
            right_avg.x /= norm
            right_avg.y /= norm
            right_avg.z /= norm

        p1 = offset_location(loc1, right_avg, w)
        p2 = offset_location(loc1, right_avg, -w)
        p3 = offset_location(loc2, right_avg, -w)
        p4 = offset_location(loc2, right_avg, w)
        box_points = [p1, p2, p3, p4]


        length = p1.distance(p4)
        width = p1.distance(p2)
        height = 1.0


        # Centro z corretto: alza di metà altezza sopra il terreno
        avg_z = (p1.z + p2.z + p3.z + p4.z) * 0.25
        center = carla.Location(
            (p1.x + p2.x + p3.x + p4.x) * 0.25,
            (p1.y + p2.y + p3.y + p4.y) * 0.25,
            avg_z + height / 2.0
        )


        
        extent = carla.Vector3D(length / 2, width / 2, height / 2)
        bbox = carla.BoundingBox(center, extent)
        area=length*width
        sizes = [width,length,area]
        
        vec = p4 - p1
        yaw = np.degrees(np.arctan2(vec.y, vec.x))
        rotation = carla.Rotation(pitch=0.0, yaw=yaw, roll=0.0)
        return bbox,rotation,center,sizes
def follow_lanes(map):
    step=0.2
    xodr_map=map.to_opendrive()
    lanes_dict = parse_xodr_from_string(xodr_map)
    lanes_waypoints=[]
    #print(lanes_dict)
    for lane in lanes_dict:
        print("Analizzo lane: ",lane)
        current_dist=0
        lane_wps=[]
        road_id=int(lane["road_id"])
        lane_id=int(lane["lane_id"])
        wp=""
        while (wp!=None):
            wp=map.get_waypoint_xodr(road_id, lane_id, current_dist)
            current_dist+=step
            if(wp!=None):
                lane_wps.append(wp)
        #print("Lane(Road: ",road_id,"): " ,lane_id," analizzata,",len(lane_wps)," waypoints trovati")
        lanes_waypoints.append(lane_wps)
    print("Totale lanes shoulder trovate: ",len(lanes_waypoints))
    return lanes_waypoints

def draw_segmented_shoulderV2(world, path, vehicles, all_bounding_boxes):
    '''Estrae bb dei parcheggi lungo una shoulder lane.
       Approssima curve spezzandole ricorsivamente'''

    # Troviamo gli stop point (cioè i non parcheggi)
    stop_points_ids = set()
    for wp in path:
        if wp.is_junction:
            stop_points_ids.add(wp.id)
            continue

        check_location = carla.Location(
            wp.transform.location.x,
            wp.transform.location.y,
            wp.transform.location.z + 0.8
        )
        for v in vehicles:
            if v.bounding_box.contains(check_location, v.get_transform()):
                stop_points_ids.add(wp.id)
                break
    
    # distanza punto-retta in 2D, x stimare curvatura del segmento
    def point_line_distance_2d(p, a, b):
        px, py = p.x, p.y
        ax, ay = a.x, a.y
        bx, by = b.x, b.y

        dx = bx - ax
        dy = by - ay
        if dx == 0 and dy == 0:
            return 0.0

        t = ((px - ax) * dx + (py - ay) * dy) / (dx*dx + dy*dy)
        proj_x = ax + t * dx
        proj_y = ay + t * dy

        return ((px - proj_x)**2 + (py - proj_y)**2) ** 0.5

    # parametri
    CURVE_DIST_TH = 1.0 # se distanza punto-retta > 1.0 è una curva
    MIN_SEG_LEN   = 5 # numero min waypoint x processare segmento
    MAX_DEPTH     = 3 # profondità max ricorsione

    # funzione ricorsiva per processare un segmento
    def process_segment(segment, depth):

        if len(segment) < MIN_SEG_LEN:
            return

        start = segment[0].transform.location
        end   = segment[-1].transform.location
        mid   = segment[len(segment) // 2].transform.location

        # distanza da M a retta start-end come stima di curvatura
        dist = point_line_distance_2d(mid, start, end)

        # segmento curvo -> split ricorsivo
        if dist > CURVE_DIST_TH and depth < MAX_DEPTH:
            #print("SPLIT ricorsivo")
            mid_idx = len(segment) // 2
            process_segment(segment[:mid_idx + 1], depth + 1)
            process_segment(segment[mid_idx:], depth + 1)
        # segmento rettilineo -> calcolo bb
        else:
            bbox, rotation, center, sizes = calculate_bounding_box_points(
                segment[0], segment[-1], world
            )
            width  = sizes[0]
            length = sizes[1]

            if width > 0.9 and length > 1:
                all_bounding_boxes.append((bbox, rotation, sizes))

    # scansione path e costruzione segmenti 
    i = 0
    while i < len(path):
        # skip stop points
        if path[i].id in stop_points_ids:
            i += 1
            continue
        
        # segmento continuo parcheggiabile (non stop points)
        segment = []
        while i < len(path) and path[i].id not in stop_points_ids:
            segment.append(path[i])
            i += 1
        # processiamo segment trovato (per capire se curva o no)
        if len(segment) > 2:
            process_segment(segment, depth=0)



def getParkingSpotsBoundingBoxes(world,with_rotation=False,with_metrics=False):
    map = world.get_map()
    vehicles = world.get_actors().filter("vehicle.*")   
    all_bounding_boxes = []    
    lanes_wps=follow_lanes(map)
    for lane_wps in lanes_wps:
            draw_segmented_shoulderV2(world,lane_wps,vehicles,all_bounding_boxes)
            
    print("Parcheggi: ",len(all_bounding_boxes))
  


    if(with_rotation):
        if(with_metrics):
            return all_bounding_boxes
        else:
           return [(t[0], t[1])for t in all_bounding_boxes]
    else:
        return [t[0] for t in all_bounding_boxes]
