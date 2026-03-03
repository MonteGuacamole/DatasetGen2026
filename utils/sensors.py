import numpy as np
class SensorData:
    def __init__(self, vehicle, camera):
        self.frame = None
        self.image = None
        self.seg_image = None
        self.vehicle = vehicle
        self.camera = camera
        self.timestamp = None


    
    def process_rgb_image(self, image):
        self.image = image
        self.frame = image.frame
        self.timestamp = image.timestamp
        self.vehicle_transform = self.vehicle.get_transform()
        self.camera_transform = self.camera.get_transform()

    def process_seg_image(self, seg_image):
        self.seg_image = seg_image
def decode_depth_image(depth_img):
    # Assicurati che convert non sia chiamato: lavoriamo sull'immagine raw

    # Step 1: crea array numpy (da raw_data, 4 canali RGBA)
    array = np.frombuffer(depth_img.raw_data, dtype=np.uint8)
    array = np.reshape(array, (depth_img.height, depth_img.width, 4))

    # Step 2: estrai i canali RGB
    R = array[:, :, 0].astype(np.uint32)
    G = array[:, :, 1].astype(np.uint32)
    B = array[:, :, 2].astype(np.uint32)

    # Step 3: calcolo normalizzato secondo formula CARLA
    normalized = (R + G * 256 + B * 256 * 256) / (256**3 - 1)

    # Step 4: profondità in metri
    depth_meters = 1000.0 * normalized  # in metri

    return depth_meters