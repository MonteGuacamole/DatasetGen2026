
import logging

def setup_logging():
    """Configura il sistema di logging"""
    # Crea formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S'
    )
    
    # Handler per console
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    
    # Handler per file
    file_handler = logging.FileHandler('carla_dataset_generation.log')
    file_handler.setFormatter(formatter)
    
    # Configura logger principale
    logger = logging.getLogger('DatasetGenerator')
    logger.setLevel(logging.INFO)
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger
def format_time(seconds):
    """Formatta il tempo in ore, minuti e secondi"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    elif minutes > 0:
        return f"{minutes}m {secs}s"
    else:
        return f"{secs}s"
def print_final_stats(logger, root_folder, frame_counter, saved_frames, total_annotations, parking_spots_detected, total_elapsed_formatted, avg_fps, avg_annotations):
    logger.info("=== STATISTICHE FINALI ===")
    logger.info(f"Tempo totale di esecuzione: {total_elapsed_formatted}")
    logger.info(f"Frame processati: {frame_counter}")
    logger.info(f"Frame salvati: {saved_frames}")
    logger.info(f"Parcheggi totali rilevati: {parking_spots_detected}")
    logger.info(f"Annotazioni totali: {total_annotations}")
    logger.info(f"FPS medio: {avg_fps:.2f}")
    logger.info(f"Annotazioni medie per frame salvato: {avg_annotations:.2f}")
    logger.info(f"Dataset salvato in: {root_folder}")