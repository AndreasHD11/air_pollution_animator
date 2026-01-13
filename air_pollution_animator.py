"""
Air Pollution Animation System
(V7.2 - Optimized for Point Data)
"""
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import os
import json
from tqdm import tqdm
import matplotlib
from matplotlib.colors import to_rgba_array # Import the RGBA converter

matplotlib.use('Agg')  # Use non-interactive backend

class AirPollutionAnimator:
    def __init__(self, config_file):
        if not config_file or not os.path.exists(config_file):
            raise FileNotFoundError(f"Configuration file was not found at: {config_file}")

        self.config = self.load_config(config_file)
        self.gdf = None
        self.fig = None
        self.ax = None
        self.map_center = None
        self.max_distance = None
        self.geometry_type = None
        self.background_img = None

    def load_config(self, config_file):
        print(f"Loading configuration from {config_file}")
        with open(config_file, 'r') as f:
            config = json.load(f)

        required_keys = [
            'city_name', 'input_files', 'output_folder', 'map_bounds',
            'animation_duration', 'frame_rate', 'column_mapping', 'color_ranges'
        ]
        for key in required_keys:
            if key not in config:
                raise ValueError(f"Error: Missing required key '{key}' in your config file.")
        return config

    def load_and_prepare_data(self, input_files):
        if self.gdf is not None: return

        print("Loading and preparing data...")
        gdfs = [gpd.read_file(f) for f in input_files]
        self.gdf = gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True)).dropna(subset=['geometry'])
        self.gdf = self.gdf[self.gdf.geometry.is_valid]

        self.geometry_type = self.gdf.geometry.geom_type.iloc[0]
        print(f"Detected geometry type: {self.geometry_type}")

        if self.gdf.crs.to_epsg() != 4326:
            self.gdf = self.gdf.to_crs(epsg=4326)

        bounds = self.gdf.total_bounds
        self.map_center = ((bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2)

        centroids = self.gdf.geometry.centroid
        self.gdf['dist_from_center'] = np.sqrt(
            (centroids.x - self.map_center[0])**2 + (centroids.y - self.map_center[1])**2
        )
        self.max_distance = self.gdf['dist_from_center'].max()

        self.extract_pollution_values()

        if self.config.get('background_image'):
            if os.path.exists(self.config['background_image']):
                self.background_img = plt.imread(self.config['background_image'])
                print(f"Successfully loaded background image: {self.config['background_image']}")
            else:
                print(f"Warning: Background image not found at {self.config['background_image']}. Skipping.")
                self.background_img = None

        print(f"Data ready for {len(self.gdf)} features.")

    def extract_pollution_values(self):
        pollution_type = self.config['pollution_type']
        column_map = self.config['column_mapping']
        pollution_column = column_map.get(pollution_type)
        color_ranges = self.config['color_ranges']

        if not pollution_column or pollution_column not in self.gdf.columns:
            raise ValueError(
                f"Pollution column '{pollution_column}' for type '{pollution_type}' not found in data. "
                f"Available columns: {list(self.gdf.columns)}"
            )

        self.gdf['value'] = pd.to_numeric(self.gdf[pollution_column], errors='coerce').fillna(0)

        def get_color(val):
            for min_v, max_v, color in color_ranges:
                if min_v <= val < max_v: return color
            return color_ranges[-1][2]
        self.gdf['hex_color'] = self.gdf['value'].apply(get_color)

        min_val, max_val = self.gdf['value'].min(), self.gdf['value'].max()

        if self.geometry_type == 'Point':
            style = self.config.get('point_style', {})
            min_size, max_size = style.get('min_size', 1), style.get('max_size', 15)
            min_alpha, max_alpha = style.get('min_alpha', 0.4), style.get('max_alpha', 0.9)

            if max_val > min_val:
                norm_val = (self.gdf['value'] - min_val) / (max_val - min_val)
                self.gdf['marker_size'] = min_size + norm_val * (max_size - min_size)
                self.gdf['marker_alpha'] = min_alpha + norm_val * (max_alpha - min_alpha)
            else:
                self.gdf['marker_size'] = min_size
                self.gdf['marker_alpha'] = min_alpha

            # --- NEW: Pre-calculate the final RGBA color for each point ---
            rgba_colors = to_rgba_array(self.gdf['hex_color'])
            rgba_colors[:, 3] = self.gdf['marker_alpha'] # Set the alpha channel
            self.gdf['rgba_color'] = list(rgba_colors)

        else:  # LineString change width here!
            min_lw, max_lw = 0.6, 2
            min_alpha, max_alpha = 0.3, 0.95
            if max_val > min_val:
                norm_val = (self.gdf['value'] - min_val) / (max_val - min_val)
                self.gdf['line_width'] = min_lw + norm_val * (max_lw - min_lw)
                self.gdf['line_alpha'] = min_alpha + norm_val * (max_alpha - min_alpha)
            else:
                self.gdf['line_width'] = min_lw
                self.gdf['line_alpha'] = min_alpha

            print(f"DEBUG: Line widths calculated. Min: {self.gdf['line_width'].min():.2f}, "
                  f"Max: {self.gdf['line_width'].max():.2f}, "
                  f"Avg: {self.gdf['line_width'].mean():.2f}")


    def setup_plot(self):
        if self.fig: return
        width_px, height_px = self.config['output_size']
        dpi = 150 if self.config['high_quality'] else 100
        self.fig, self.ax = plt.subplots(figsize=(width_px / dpi, height_px / dpi), dpi=dpi)
        self.fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
        if self.config['transparent_background'] and not self.background_img:
            self.fig.patch.set_alpha(0)
            self.ax.patch.set_alpha(0)

    def create_frame(self, frame_num, total_frames):
        progress = frame_num / (total_frames - 1) if total_frames > 1 else 1
        self.ax.clear()
        self.ax.axis('off')

        bounds = self.config['map_bounds']
        if self.background_img is not None and bounds:
            self.ax.imshow(self.background_img, extent=(bounds[0], bounds[2], bounds[1], bounds[3]))

        reveal_radius = progress * self.max_distance
        features_to_draw = self.gdf[self.gdf['dist_from_center'] <= reveal_radius]

        if not features_to_draw.empty:
            if self.geometry_type == 'Point':
                # --- NEW: Replaced the inefficient loop with a single, optimized plot call ---
                self.ax.scatter(
                    features_to_draw.geometry.x,
                    features_to_draw.geometry.y,
                    s=features_to_draw['marker_size'],
                    c=features_to_draw['rgba_color'], # Use the pre-calculated RGBA colors
                    marker='o',
                    edgecolors='none'
                )
            else:  # LineString
                features_to_draw.plot(
                    ax=self.ax, color=features_to_draw['hex_color'],
                    linewidth=features_to_draw['line_width'] * 3.0,
                    alpha=0.5, capstyle='round'
                )
                features_to_draw.plot(
                    ax=self.ax, color=features_to_draw['hex_color'],
                    linewidth=features_to_draw['line_width'],
                    capstyle='round'
                )

        zoom = self.config.get('zoom_effect', {})
        if zoom.get('enabled') and bounds:
            start_scale, end_scale = zoom.get('start_scale', 1.0), zoom.get('end_scale', 1.0)
            current_scale = start_scale + (end_scale - start_scale) * progress
            center_x, center_y = (bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2
            width, height = (bounds[2] - bounds[0]) * current_scale, (bounds[3] - bounds[1]) * current_scale
            self.ax.set_xlim(center_x - width / 2, center_x + width / 2)
            self.ax.set_ylim(center_y - height / 2, center_y + height / 2)
        elif bounds:
            self.ax.set_xlim(bounds[0], bounds[2])
            self.ax.set_ylim(bounds[1], bounds[3])

        self.ax.set_aspect('equal', adjustable='box')

    def create_animation(self):
        print(f"Creating animation for {self.config['city_name']}")
        self.load_and_prepare_data(self.config['input_files'])
        self.setup_plot()

        total_frames = self.config['animation_duration'] * self.config['frame_rate']
        output_dir = self.config['output_folder']
        os.makedirs(output_dir, exist_ok=True)

        print(f"Rendering {total_frames} frames...")
        for frame_num in tqdm(range(total_frames), desc="Rendering frames"):
            self.create_frame(frame_num, total_frames)
            frame_path = os.path.join(output_dir, f"{self.config['city_name'].lower()}_pollution_{frame_num:05d}.png")
            save_kwargs = {'dpi': self.fig.dpi, 'bbox_inches': 'tight', 'pad_inches': 0}
            if self.config['transparent_background'] and not self.background_img:
                save_kwargs['transparent'] = True
            self.fig.savefig(frame_path, **save_kwargs)

        plt.close(self.fig)
        print(f"\n✅ Animation frames saved to: {output_dir}")

    def create_preview(self, preview_frames=5):
        print("Creating preview frames...")
        self.load_and_prepare_data(self.config['input_files'])
        self.setup_plot()

        output_dir = os.path.join(self.config['output_folder'], 'preview')
        os.makedirs(output_dir, exist_ok=True)

        total_frames = self.config['animation_duration'] * self.config['frame_rate']

        for i in range(preview_frames):
            progress = i / (preview_frames - 1) if preview_frames > 1 else 1
            frame_num = int(progress * (total_frames - 1))
            self.create_frame(frame_num, total_frames)
            frame_path = os.path.join(output_dir, f"preview_frame_{i+1}.png")
            self.fig.savefig(frame_path, dpi=self.fig.dpi)
            print(f"Saved preview frame: {frame_path}")

        plt.close(self.fig)
        self.gdf = None
        self.fig = None
        print(f"✅ Preview frames saved to: {output_dir}")