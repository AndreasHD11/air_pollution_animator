#!/usr/bin/env python3
"""
Setup script for Air Pollution Animation (V3.1 - Corrected)

--- WORKFLOW INSTRUCTIONS ---

1. CONFIGURE THE SCRIPT:
   - Scroll down to the `AirPollutionSetup` class.
   - In the `self.cities_config` dictionary, add or edit an entry for your city.
   - You MUST define the `bounds`, `source_epsg`, and `column_mapping`.

2. CREATE PROJECT FOLDERS:
   - Run this command in your terminal:
   - > python setup_air_pollution.py setup your_city_name

3. ADD YOUR DATA:
   - Place your raw data files (either .shp or .geojson) into the
   - `your_city_name_air_pollution/data/` directory that was just created.

4. PROCESS DATA & CREATE CONFIG:
   - Run this command to convert data and generate the configuration file:
   - > python setup_air_pollution.py process your_city_name
   - **This will print the exact Bounding Box coordinates needed for your map.**

5. EXPORT BACKGROUND MAP:
   - Open QGIS, load a basemap layer (e.g., OpenStreetMap, CartoDB Dark Matter).
   - Go to 'Project' -> 'Import/Export' -> 'Export Map to Image'.
   - In the export settings, under 'Extent', **use the Bounding Box coordinates
     that were printed in the previous step.**
   - Save the image to `your_city_name_air_pollution/background/your_city_name_background.png`.

6. RUN THE ANIMATION:
   - The setup script will have created a run script for you. Execute it:
   - > python run_your_city_name_animation.py
   - Follow the prompts to generate the preview and the final animation frames.
--------------------------------------------------------------------------
"""

import os
import json
from pathlib import Path
import geopandas as gpd
import sys # <-- Make sure sys is imported at the top

class AirPollutionSetup:
    def __init__(self):
        # --- PRIMARY CONFIGURATION AREA ---
        self.cities_config = {
            'bengaluru': {
                'name': 'Bengaluru',
                'bounds': [77.480, 12.922, 77.719, 13.057],
                'source_epsg': 4326,
                'column_mapping': {
                    'PM2.5': 'PMf', 'black_carbon': 'BCf', 'ultrafine_particles': 'Pcc'
                },
                'animation_duration': 8
            },
            'london': {
                'name': 'London',
                'bounds': [-0.194, 51.467, -0.024, 51.563],
                'source_epsg': 4326,
                'column_mapping': {
                    'NO2': 'VALUE'
                },
                'animation_duration': 8
            },
            'oakland': {
                'name': 'Oakland',
                'bounds': [-122.437, 37.638, -122.043, 37.860],
                'source_epsg': 4326,
                'column_mapping': {
                    'NO2': 'NO2_Mean'
                },
                'animation_duration': 8
            },
            'san_francisco': {
                'name': 'San Francisco',
                'bounds': [-122.519, 37.72, -122.379, 37.799],
                'source_epsg': 4326,
                'column_mapping': {
                    'NO2': 'NO2'
                },
                'animation_duration': 8
            },
            'dublin': {
                'name': 'Dublin',
                'bounds': [-6.387, 53.245, -6.186, 53.368],
                'source_epsg': 4326,
                'column_mapping': {
                    'PM2.5': 'PM25_ugm3'
                },
                'animation_duration': 8
            }
        }

    def create_project_structure(self, city_name):
        # This function is correct as-is
        city_name = city_name.lower()
        folders = [
            f'{city_name}_air_pollution', f'{city_name}_air_pollution/data',
            f'{city_name}_air_pollution/geojson', f'{city_name}_air_pollution/background',
            f'{city_name}_air_pollution/animation_frames'
        ]
        for folder in folders:
            os.makedirs(folder, exist_ok=True)
        print(f"--> Created project structure in: {city_name}_air_pollution/")
        return f'{city_name}_air_pollution'

    def convert_to_geojson(self, input_files, output_dir, source_epsg=None):
        # This function is correct as-is
        geojson_files = []
        for file_path in input_files:
            try:
                print(f"Converting {file_path.name}...")
                gdf = gpd.read_file(file_path)
                if source_epsg and gdf.crs is None:
                    gdf.set_crs(epsg=source_epsg, inplace=True)
                if gdf.crs and gdf.crs.to_epsg() != 4326:
                    gdf = gdf.to_crs(epsg=4326)
                output_path = Path(output_dir) / f"{file_path.stem}.geojson"
                gdf.to_file(output_path, driver='GeoJSON')
                geojson_files.append(str(output_path))
                print(f"  -> Saved: {output_path}")
            except Exception as e:
                print(f"Error converting {file_path.name}: {e}")
        return geojson_files

    def create_animation_config(self, city_name, geojson_files):
        city_name_lower = city_name.lower()
        city_info = self.cities_config.get(city_name_lower, {})
        project_dir = f'{city_name_lower}_air_pollution'
        bounds = city_info.get('bounds')
        print("\n--- IMPORTANT ---")
        print(f"Bounding Box for GIS: {bounds}")
        background_path = os.path.join(project_dir, 'background', f'{city_name_lower}_background.png')
        print(f"Save background map as: {background_path}\n")

        # --- NEW: Dictionary to hold all color schemes ---
        color_schemes = {
            'PM2.5': [
                [0, 20, '#90EE90'], [20, 40, '#FFFF00'], [40, 60, '#FFA500'],
                [60, 80, '#FF4500'], [80, 100, '#FF0000'], [100, 120, '#8B0000'],
                [120, 140, '#800080'], [140, 160, '#4B0082'], [160, 999999, '#000080']
            ],
            'NO2': [
                [0, 10, '#ffffdb'], [10, 20, '#ffff9d'], [20, 40, '#ffe200'],
                [40, 60, '#ff6800'], [60, 100, '#f40000'], [100, 200, '#800080'],
                [200, 9999, '#000080']
            ]
            # You can add more schemes here, e.g., 'O3': [...]
        }

        # --- NEW: Logic to select the correct color scheme ---
        # The pollution type is now set here, making it easier to change.
        pollution_type_to_use = 'NO2' # Change this to 'PM2.5' for Bengaluru
        selected_color_range = color_schemes.get(pollution_type_to_use, [])
        if not selected_color_range:
            print(f"Warning: No color scheme found for '{pollution_type_to_use}'. Using default.")
            selected_color_range = color_schemes['PM2.5']


        config = {
            'city_name': city_info.get('name', city_name),
            'input_files': geojson_files,
            'output_folder': os.path.join(project_dir, 'animation_frames'),
            'map_bounds': bounds,
            'background_image': background_path,
            'animation_duration': city_info.get('animation_duration', 10),
            'frame_rate': 30,
            'output_size': [1920, 1080], 'high_quality': True, 'transparent_background': True,
            'pollution_type': pollution_type_to_use, # Use the selected type
            'column_mapping': city_info.get('column_mapping'),
            'zoom_effect': { 'enabled': False, 'start_scale': 1.0, 'end_scale': 1.0 },
            'point_style': { 'min_size': 1, 'max_size': 15, 'min_alpha': 0.4, 'max_alpha': 0.9 },
            'color_ranges': selected_color_range # Use the selected color range
        }
        
        config_path = os.path.join(project_dir, 'config.json')
        with open(config_path, 'w') as f:
            json.dump(config, f, indent=2)
        print(f"--> Configuration saved to: {config_path}")
        return config_path

    def process_data(self, city_name):
        # This function is correct as-is
        city_name_lower = city_name.lower()
        city_info = self.cities_config.get(city_name_lower)
        project_dir = f'{city_name_lower}_air_pollution'
        data_dir = Path(project_dir) / 'data'
        geojson_dir = Path(project_dir) / 'geojson'
        input_files = list(data_dir.glob('**/*.shp')) + list(data_dir.glob('**/*.geojson'))
        if not input_files:
            print(f"Error: No .shp or .geojson files found in {data_dir}!")
            return []
        geojson_files = self.convert_to_geojson(input_files, geojson_dir, city_info.get('source_epsg'))
        if geojson_files:
            self.create_animation_config(city_name_lower, geojson_files)
            print(f"\n--> {city_info['name']} data processed successfully!")
            return geojson_files
        return []

    # ===== ADD THIS FUNCTION BACK IN =====
    def create_run_script(self, city_name):
        city_name_lower = city_name.lower()
        script_path = f'run_{city_name_lower}_animation.py'
        script_content = f"""#!/usr/bin/env python3
import sys, os
sys.path.append('.')
from air_pollution_animator import AirPollutionAnimator

def main():
    config_path = '{city_name_lower}_air_pollution/config.json'
    try:
        animator = AirPollutionAnimator(config_file=config_path)
    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {{e}}")
        return

    animator.create_preview(preview_frames=5)
    
    try:
        response = input("\\nPreview generated. Create full animation? (y/n): ")
        if response.lower() == 'y':
            animator.create_animation()
        else:
            print("Full animation skipped.")
    except KeyboardInterrupt:
        print("\\nOperation cancelled.")

if __name__ == "__main__":
    main()
"""
        with open(script_path, 'w') as f:
            f.write(script_content)
        os.chmod(script_path, 0o755)
        print(f"--> Run script created: python {script_path}")
        return script_path

# ===== REPLACE THE main() PLACEHOLDER WITH THIS =====
def main():
    """
    Command-line interface for the setup script.
    Parses arguments like 'setup' or 'process'.
    """
    setup = AirPollutionSetup()

    if len(sys.argv) < 3:
        print("Usage: python setup_air_pollution.py <command> <city_name>")
        print("Commands:")
        print("  setup <city>   - Creates project folder structure.")
        print("  process <city> - Converts data and creates config/run scripts.")
        print(f"Available cities in config: {list(setup.cities_config.keys())}")
        return

    command = sys.argv[1].lower()
    city_name = sys.argv[2].lower()

    if city_name not in setup.cities_config:
        print(f"Error: City '{city_name}' is not defined in the cities_config dictionary.")
        print("Please edit setup_air_pollution.py to add its configuration.")
        return
    
    if command == 'setup':
        setup.create_project_structure(city_name)
        print(f"\nNext step: Add data files to '{city_name}_air_pollution/data/'")
        print(f"Then run: python {sys.argv[0]} process {city_name}")

    elif command == 'process':
        geojson_files = setup.process_data(city_name)
        if geojson_files:
            setup.create_run_script(city_name)
    else:
        print(f"Error: Invalid command '{command}'. Use 'setup' or 'process'.")

if __name__ == "__main__":
    main()