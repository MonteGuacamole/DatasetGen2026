import numpy as np
import math
import cv2
import carla
def custom_dot_prod(vec1,vec2):
     dot = 0
     dot = vec1.x*vec2.x+vec1.y*vec2.y+vec1.z*vec2.z
     return dot
def build_camera_matrix(width, height, fov):
    focal = width / (2.0 * np.tan(np.radians(fov / 2)))
    K = np.array([
        [focal, 0, width / 2],
        [0, focal, height / 2],
        [0, 0, 1]
    ])
    return K

def project_point(point, K):
    x = (K[0, 0] * point.x / point.z) + K[0, 2]
    y = (K[1, 1] * point.y / point.z) + K[1, 2]
    return x, y
def order_points(pts):
    # Calcola il centroide
    center = np.mean(pts, axis=0)
    
    # Calcola gli angoli di ogni punto rispetto al centro
    angles = np.arctan2(pts[:,1] - center[1], pts[:,0] - center[0])
    
    # Ordina i punti in senso orario (angoli crescenti)
    # Nota: arctan2 restituisce angoli da -pi a pi, l'ordinamento sarà anticlockwise,
    # per senso orario invertiamo l'ordine
    ordered_indices = np.argsort(angles)[::-1]
    
    return pts[ordered_indices]


##############################
#FUNZIONI PER PROIEZIONE IN 2D
##############################
def offset_location(loc, vec, scale):
    return carla.Location(loc.x + vec.x * scale,
                          loc.y + vec.y * scale,
                          loc.z + vec.z * scale)

def build_projection_matrix(camera_bp):
    
    w = camera_bp.get_attribute("image_size_x").as_int()
    h = camera_bp.get_attribute("image_size_y").as_int()
    fov = camera_bp.get_attribute("fov").as_float()
    focal = w / (2.0 * np.tan(fov * np.pi / 360.0))
    K = np.identity(3)
    K[0, 0] = K[1, 1] = focal
    K[0, 2] = w / 2.0
    K[1, 2] = h / 2.0
    return K, w, h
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
def calculate_image_angle(p1, p2):
    """
    Calcola l'angolo in gradi tra il vettore p1 → p2 e l'asse X dell'immagine (orizzontale).

    Parametri:
    - p1, p2: tuple o array/lista con 2 elementi (x, y), coordinate 2D immagine.

    Ritorna:
    - angolo in gradi (float), positivo verso il basso se l'origine è in alto a sinistra (come in OpenCV)
    """
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]

    angolo_rad = math.atan2(dy, dx)
    angolo_deg = math.degrees(angolo_rad)

    return angolo_deg
def is_behind(point,camera):
    left=False
    right=False
    forward_vec = camera.get_transform().get_forward_vector()
    right_vec = camera.get_transform().get_right_vector()
    ray = point - camera.get_transform().location

    dot = custom_dot_prod(forward_vec, ray)
    side = custom_dot_prod(right_vec, ray)
    dir= ""
    if dot < 0:
        if side > 0:
            right=True
            dir="R"
        else:
            left=True
            dir = "L"
    return left or right, dir
def intersect_rectangle_border(p0, alpha, W, H):
    x0, y0 = p0
    dx = math.cos(alpha)
    dy = math.sin(alpha)
    intersezioni = []

    if dx != 0:
        # Lato sinistro (x = 0)
        t = (0 - x0) / dx
        if t > 0:
            y = y0 + t * dy
            if 0 <= y <= H:
                intersezioni.append((t, (0, y)))
        # Lato destro (x = W)
        t = (W - x0) / dx
        if t > 0:
            y = y0 + t * dy
            if 0 <= y <= H:
                intersezioni.append((t, (W, y)))

    if dy != 0:
        # Lato alto (y = 0)
        t = (0 - y0) / dy
        if t > 0:
            x = x0 + t * dx
            if 0 <= x <= W:
                intersezioni.append((t, (x, 0)))
        # Lato basso (y = H)
        t = (H - y0) / dy
        if t > 0:
            x = x0 + t * dx
            if 0 <= x <= W:
                intersezioni.append((t, (x, H)))

    if not intersezioni:
        return None  # Nessuna intersezione

    # Prendi il punto con il t più piccolo (più vicino)
    return min(intersezioni, key=lambda tup: tup[0])[1]



def is_occluded(vert,world,camera):
                            
    occluding_points = world.cast_ray(vert, camera.get_transform().location)
    return (len(occluding_points) > 0)
###############################
#FUNZIONI SENSORI
###############################




###############################
#FUNZIONI CALCOLO BOUNDING BOX
###############################
def calculate_polygonal_bounding_box(bbox,camera,K,world_2_camera,image_w,image_h):
    verts = [v for v in bbox.get_world_vertices(carla.Transform())]
    externals=0
    selected_verts=[verts[0],verts[2],verts[4],verts[6]]

    P0_behind,dir0 = is_behind(selected_verts[0],camera)
    P2_behind,dir2 = is_behind(selected_verts[1],camera)
    P4_behind,dir4 = is_behind(selected_verts[2],camera)
    P6_behind,dir4 = is_behind(selected_verts[3],camera)
    p0 = get_image_point(selected_verts[0], K, world_2_camera)
    p2 = get_image_point(selected_verts[1], K, world_2_camera)
    p4 = get_image_point(selected_verts[2], K, world_2_camera)
    p6 = get_image_point(selected_verts[3], K, world_2_camera)

    P0_external = P0_behind or is_outside_frame(p0,image_w,image_h)
    P2_external = P2_behind or is_outside_frame(p2,image_w,image_h)
    P4_external = P4_behind or is_outside_frame(p4,image_w,image_h)
    P6_external = P6_behind or is_outside_frame(p6,image_w,image_h)

    externals = sum([P0_external, P2_external, P4_external, P6_external])


    forward_vec = bbox.rotation.get_forward_vector()



    if(P4_external and not P0_external):
            v1 = verts[0]
            
            referencePoint = offset_location(v1,forward_vec,0.1)
            P = get_image_point(referencePoint, K, world_2_camera)

            alpha_p=calculate_image_angle(p0,P)

            pP = intersect_rectangle_border(p0, np.radians(alpha_p), image_w-1, image_h-1)
            if(pP != None):
                p4=pP


    elif(P0_external and not P4_external):
            v4 = verts[4]
            
            referencePoint = offset_location(v4,forward_vec,-0.1)
            P = get_image_point(referencePoint, K, world_2_camera)

            alpha_p=calculate_image_angle(p4,P)


            pP = intersect_rectangle_border(p4, np.radians(alpha_p), image_w-1, image_h-1)
            if(pP != None):
                p0=pP


    if(P6_external and not P2_external):
            v2 = verts[2]
            
            referencePoint = offset_location(v2,forward_vec,0.1)
            P = get_image_point(referencePoint, K, world_2_camera)

            alpha_p=calculate_image_angle(p2,P)
            
            pP = intersect_rectangle_border(p2, np.radians(alpha_p), image_w-1, image_h-1)
            if(pP != None):
                p6=pP


    elif(P2_external and not P6_external):
        v6 = verts[6]
        
        referencePoint = offset_location(v6,forward_vec,-0.1)
        P = get_image_point(referencePoint, K, world_2_camera)

        alpha_p=calculate_image_angle(p6,P)
        
        pP = intersect_rectangle_border(p6, np.radians(alpha_p), image_w-1, image_h-1)
        if(pP != None):
            p2=pP
    return p0,p2,p4,p6,externals
def order_points(pts):
    # Calcola il centroide
    center = np.mean(pts, axis=0)
    
    # Calcola gli angoli di ogni punto rispetto al centro
    angles = np.arctan2(pts[:,1] - center[1], pts[:,0] - center[0])
    
    # Ordina i punti in senso orario (angoli crescenti)
    # Nota: arctan2 restituisce angoli da -pi a pi, l'ordinamento sarà anticlockwise,
    # per senso orario invertiamo l'ordine
    ordered_indices = np.argsort(angles)[::-1]
    
    return pts[ordered_indices]
def calculate_RBB_mask(pts,cropped,x,y):
                                                    
            pts_local = pts - np.array([x, y])  # Sottrai x e y da ogni punto
            pts_local = pts_local.astype(np.int32)
            mask = np.zeros((cropped.shape[0], cropped.shape[1]), dtype=np.uint8)
            cv2.fillPoly(mask, [pts_local], 255)
            return mask
def calulate_RBB_occlusion(pts,raw_seg):
    src_pts = order_points(pts)
    x, y, w, h = cv2.boundingRect(np.int32(src_pts))
    cropped_raw = raw_seg[y:y+h, x:x+w]
    mask=calculate_RBB_mask(src_pts,cropped_raw,x,y)
    cropped_r_channel = cropped_raw[:,:,2]
    masked_r_channel = cv2.bitwise_and(cropped_r_channel, cropped_r_channel, mask=mask)
    occlusion=1 # valore di default
    if masked_r_channel is not None:
        counts = np.bincount(masked_r_channel.ravel())

        counts_dict = {i: c for i, c in enumerate(counts) if c > 0}
        masked_pixels =  w*h - counts_dict.get(0,0)
        
        if(masked_pixels>0):
            road_pixels = counts_dict.get(24,0) #Linee
            road_pixels+= counts_dict.get(1,0) #Strada
            occlusion=1-road_pixels/masked_pixels
    return occlusion#RITORNO 1 anche se masked none-> devo evitare di disegnare quelle BB





