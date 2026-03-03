import xml.etree.ElementTree as ET
#Per trovare le lane di tipo shoulder a partire dal file xodr(opendrive 1.4)

def parse_xodr_from_string(xodr_content, min_width=1.5):
    root = ET.fromstring(xodr_content)
    shoulder_lanes = []

    for road in root.findall('road'):
        road_id = road.get('id')

        for lane_section in road.findall('.//laneSection'):
            for side in ['left', 'right']:
                side_elem = lane_section.find(side)
                if side_elem is not None:
                    for lane in side_elem.findall('lane'):
                        lane_id = lane.get('id')
                        lane_type = lane.get('type')

                        if lane_type and lane_type.lower() == 'shoulder':
                            width_elem = lane.find('width')
                            if width_elem is not None:
                                try:
                                    a = float(width_elem.get('a', 0))
                                    if a > min_width:
                                        shoulder_lanes.append({
                                            'road_id': road_id,
                                            'lane_id': lane_id,
                                            'side': side,
                                            'type': lane_type,
                                            'width': a
                                        })
                                except (ValueError, TypeError):
                                    continue

    return shoulder_lanes

def parse_xodr(file_path, min_width=2.0):
    tree = ET.parse(file_path)
    root = tree.getroot()

    shoulder_lanes = []

    for road in root.findall('road'):
        road_id = road.get('id')

        for lane_section in road.findall('.//laneSection'):
            for side in ['left', 'right']:
                side_elem = lane_section.find(side)
                if side_elem is not None:
                    for lane in side_elem.findall('lane'):
                        lane_id = lane.get('id')
                        lane_type = lane.get('type')

                        if lane_type == 'shoulder':
                            # Prende il primo elemento width, se esiste
                            width_elem = lane.find('width')
                            if width_elem is not None:
                                try:
                                    a = float(width_elem.get('a', 0))
                                    if a > min_width:
                                        shoulder_lanes.append({
                                            'road_id': road_id,
                                            'lane_id': lane_id,
                                            'side': side,
                                            'type': lane_type,
                                            'width': a
                                        })
                                except (ValueError, TypeError):
                                    continue  # Salta se non è un numero valido
