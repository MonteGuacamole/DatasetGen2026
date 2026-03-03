import carla
#Vari preset per le condizioni ambientali


# ☀️ 1. Giornata chiara e soleggiata
SunnyClear = carla.WeatherParameters(
    cloudiness=0.0,
    precipitation=0.0,
    precipitation_deposits=0.0,
    wind_intensity=5.0,
    sun_azimuth_angle=90.0,
    sun_altitude_angle=75.0,
    fog_density=0.0,
    fog_distance=100.0,
    wetness=0.0
)

# 🌥️ 2. Nuvoloso leggero
CloudyLight = carla.WeatherParameters(
    cloudiness=50.0,
    precipitation=0.0,
    precipitation_deposits=0.0,
    wind_intensity=10.0,
    sun_azimuth_angle=120.0,
    sun_altitude_angle=60.0,
    fog_density=0.05,
    fog_distance=80.0,
    wetness=10.0
)

# 🌧️ 3. Pioggia moderata
Rainy = carla.WeatherParameters(
    cloudiness=80.0,
    precipitation=60.0,
    precipitation_deposits=50.0,
    wind_intensity=30.0,
    sun_azimuth_angle=130.0,
    sun_altitude_angle=45.0,
    fog_density=0.2,
    fog_distance=40.0,
    wetness=70.0
)

# 🌧️🌫️ 4. Pioggia intensa con nebbia
HeavyRainFoggy = carla.WeatherParameters(
    cloudiness=100.0,
    precipitation=100.0,
    precipitation_deposits=80.0,
    wind_intensity=60.0,
    sun_azimuth_angle=150.0,
    sun_altitude_angle=20.0,
    fog_density=0.6,
    fog_distance=15.0,
    wetness=100.0
)

# 🌙 5. Notte serena
NightClear = carla.WeatherParameters(
    cloudiness=0.0,
    precipitation=0.0,
    precipitation_deposits=0.0,
    wind_intensity=0.0,
    sun_azimuth_angle=270.0,
    sun_altitude_angle=-10.0,  # Sole sotto l’orizzonte
    fog_density=0.0,
    fog_distance=100.0,
    wetness=0.0
)

# 🌫️ 6. Alba nebbiosa
FoggyDawn = carla.WeatherParameters(
    cloudiness=30.0,
    precipitation=0.0,
    precipitation_deposits=0.0,
    wind_intensity=5.0,
    sun_azimuth_angle=80.0,
    sun_altitude_angle=10.0,
    fog_density=0.5,
    fog_distance=30.0,
    wetness=10.0
)
