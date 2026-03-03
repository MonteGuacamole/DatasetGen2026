
import glob
import os
import glob
from tqdm import tqdm
import cv2
from datetime import datetime


def create_dataset_folders():
    baseFolder = os.getenv("DATASET_ROOT", "")
    root_folder = baseFolder+"dataset-" + datetime.now().strftime("%Y%m%d_%H%M")

    # Percorsi delle sottocartelle
    subfolders = ["images/rgb","images/depth","images/lidar", "annotations/semantic","annotations/rgb-depth","annotations/lidar"]

    # Crea la cartella root
    if not os.path.exists(root_folder):
        os.makedirs(root_folder)
        print(f"Cartella root '{root_folder}' creata.")
    else:
        print(f"Cartella root '{root_folder}' già esiste.")

    # Crea le sottocartelle dentro root_folder
    for subfolder in subfolders:
        path = os.path.join(root_folder, subfolder)
        if not os.path.exists(path):
            os.makedirs(path)
            print(f"Cartella '{path}' creata.")
        else:
            print(f"Cartella '{path}' già esiste.")
    return root_folder
def get_pts_coordinates(pts):
    p0=pts[0]
    p2=pts[1]
    p4=pts[2]
    p6=pts[3]
    return p0[0],p0[1],p2[0],p2[1],p4[0],p4[1],p6[0],p6[1] #formato x0,y0,x2,y2,x4,y4,x6,y6

def get_pts_cordinates_string(pts):
    x0, y0, x2, y2, x4, y4, x6, y6 = get_pts_coordinates(pts)
    return f"{x0},{y0},{x2},{y2},{x4},{y4},{x6},{y6}"


def convert_to_yolo_obb(root_folder):
    img_dir = os.path.join(root_folder, "images/rgb")
    label_in_dir = os.path.join(root_folder, "annotations/rgb-depth")
    label_out_dir = os.path.join(root_folder, "labels/rgb")#formato yolo

    os.makedirs(label_out_dir, exist_ok=True)

    # Trova prima immagine per prendere dimensioni
    image_files = sorted(glob.glob(os.path.join(img_dir, "*.png")))
    if not image_files:
        print("Nessuna immagine trovata.")
        return
    
    first_img_path = image_files[0]
    img = cv2.imread(first_img_path)
    img_h, img_w = img.shape[:2]

    print(f"Dimensioni immagine: {img_w}x{img_h}")

    # Processa ciascuna annotazione
    label_files = sorted(glob.glob(os.path.join(label_in_dir, "*.txt")))

    for label_file in tqdm(label_files, desc="Convertendo annotazioni"):
        with open(label_file, "r") as f:
            lines = f.read().splitlines()

        yolo_lines = []
        for line in lines:
            coords = list(map(float, line.strip().replace(",", " ").split()))
            if len(coords) != 8:
                continue  # salta annotazioni errate

            norm_coords = [coords[i] / img_w if i % 2 == 0 else coords[i] / img_h for i in range(8)]

            yolo_line = "0 " + " ".join(f"{c:.6f}" for c in norm_coords)
            yolo_lines.append(yolo_line)

        filename = os.path.basename(label_file)
        out_path = os.path.join(label_out_dir, filename)
        with open(out_path, "w") as f:
            f.write("\n".join(yolo_lines))

    print(f"\n✅ Conversione completata: {len(label_files)} file in '{label_out_dir}'")



def get_dataset_annotation_RBB(pts, raw_seg, img,debug=False):
    """
    Calcola il bounding box ruotato (RBB) dai punti pts,
    calcola occlusione e disegna la bbox se occlusione < 0.4.

    Args:
        pts (np.array): punti (4x2) del poligono in immagine.
        raw_seg (np.array): immagine segmentazione raw.
        img (np.array): immagine RGB su cui disegnare.

    Returns:
        dict: annotazione con centro, dimensioni, angolo e occlusione.
    """

    rect = cv2.minAreaRect(pts)
    (cx, cy), (w, h), angle = rect

    # Assicura che w sia lato lungo, h lato corto e correggi angolo
    if w < h:
        w, h = h, w
        angle += 90

    # Calcola occlusione (usa la tua funzione, che prende punti e raw_seg)
    occlusion = calulate_RBB_occlusion(pts, raw_seg)


    # Restituisci dizionario annotazione
    annotation = {
        "cx": cx,
        "cy": cy,
        "w": w,
        "h": h,
        "angle": angle,
        "occlusion": occlusion
    }
    return annotation