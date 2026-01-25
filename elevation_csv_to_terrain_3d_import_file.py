# Open Street Kart is an arcade kart game where you race in real life areas reconstructed from Open Street Map.
# This file is part of the Open Street Kart track building workflow.
# Copyright (c) 2025 Charly Schmidt aka Picorims<picorims.contact@gmail.com> and Open Street Kart contributors

# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import csv
import math
import argparse
import numpy as np
from scipy.spatial import KDTree



def get_scale_transform(lat):
    """
    Calculate scale transformation for latitude/longitude to meters conversion.
    
    Args:
        lat: Latitude in degrees
        
    Returns:
        tuple: (latitude_scale, longitude_scale) in meters per degree
    """
    # see: https://stackoverflow.com/questions/639695/how-to-convert-latitude-or-longitude-to-meters
    # =====================================================================
    # From Ben on StackOverflow (https://stackoverflow.com/a/39540339):
    # Given you're looking for a simple formula, this is probably the simplest way
    # to do it, assuming that the Earth is a sphere with a circumference of 40075 km.
    #
    # Length in km of 1° of latitude = always 111.32 km
    #
    # Length in km of 1° of longitude = 40075 km * cos( latitude ) / 360
    # =====================================================================
    # Elevation is not scaled. Using meters.
    return (111320, 40075000 * math.cos(math.radians(lat)) / 360)

def get_elevation(neighbors, x: float, z: float) -> float:
    """
    Returns the interpolated generation based on nearest points known.
    WARNING: This is resource intensive!
    
    Args:
        neighbors: List of tuples (distance, x_meters, y_meters, elevation),
        with exactly four nearest neighbors sorted by distance.
        x: X position in meters
        z: Z position in meters (assuming Y-up coordinate system)
    """

    # see: https://www.youtube.com/watch?v=BFld4EBO2RE (Painting a Landscape with Mathematics by Inigo Quilez)
    
    # create a new list sorted so that we have a,b,c,d in clockwise order
    neighbors_sorted = sorted(neighbors, key=lambda tup: (tup[1], tup[2]))
        
    a: float = neighbors_sorted[0][3]
    b: float = neighbors_sorted[1][3]
    c: float = neighbors_sorted[2][3]
    d: float = neighbors_sorted[3][3]
    i: float = neighbors_sorted[0][1]
    j: float = neighbors_sorted[0][2]
    
    # Get the bounding box of the 4 neighbors to normalize coordinates
    x_min = min(n[1] for n in neighbors_sorted)
    x_max = max(n[1] for n in neighbors_sorted)
    z_min = min(n[2] for n in neighbors_sorted)
    z_max = max(n[2] for n in neighbors_sorted)
    
    # Normalize coordinates to 0-1 range to prevent overflow
    # Handle edge case where all points are on the same line
    x_range = x_max - x_min
    z_range = z_max - z_min
    
    if x_range == 0 or z_range == 0:
        # If neighbors are collinear, use distance-weighted average
        total_weight = sum(1.0 / (d + 0.001) for d, _, _, _ in neighbors)
        result = sum((1.0 / (d + 0.001)) * elev / total_weight for d, _, _, elev in neighbors)
        return result
    
    x_norm = (x - x_min) / x_range
    z_norm = (z - z_min) / z_range
    i_norm = (i - x_min) / x_range
    j_norm = (j - z_min) / z_range
    
    result: float = a + (b - a) * (x_norm - i_norm) + (c - a) * (z_norm - j_norm) + (a - b - c + d) * (x_norm - i_norm) * (z_norm - j_norm)
    return result


def main():
    # args
    parser = argparse.ArgumentParser(description="Convert elevation CSV to terrain_3d format.")
    parser.add_argument("input_csv", type=str, help="Path to the input CSV file containing elevation data")
    parser.add_argument("output_path_no_ext", type=str, help="Path to the output r16 file (no extension)")
    args = parser.parse_args()
    
    # read CSV
    latitudes = []
    longitudes = []
    elevations = []
    
    print(f"Reading elevation data from {args.input_csv}...")
    with open(args.input_csv, 'r', newline='') as csv_file:
        csv_reader = csv.reader(csv_file, delimiter='\t')
        next(csv_reader)  # Skip header if present
        for row in csv_reader:
            latitudes.append(float(row[0]))
            longitudes.append(float(row[1]))
            elevations.append(float(row[2]))
    
    if not latitudes or not longitudes or not elevations:
        print("No data found in the CSV file.")
        return
    
    # convert all entries to meters
    print("Converting latitude/longitude to meters...")
    
    x_coords = []
    y_coords = []
    
    
    for lat, lon in zip(latitudes, longitudes):
        lat_scale, lon_scale = get_scale_transform(lat)
        x_meters = lon * lon_scale
        y_meters = lat * lat_scale
        x_coords.append(x_meters)
        y_coords.append(y_meters)
        
    min_x: int = int(min(x_coords))
    min_y: int = int(min(y_coords))
    max_x: int = int(max(x_coords))
    max_y: int = int(max(y_coords))
    
    # Build KDTree for fast nearest neighbour lookups
    print("Building spatial index (KDTree) for fast lookups...")
    points = np.column_stack((x_coords, y_coords))
    tree = KDTree(points)
    x_array = np.array(x_coords)
    y_array = np.array(y_coords)
    z_array = np.array(elevations)
    
    # Terrain 3D requires a resolution of 1px = 1 meter.
    # So we iterate from min to max in steps of 1 meter
    # and find the four nearest neighbors to interpolate the elevation.
    print("Interpolating elevation data to 1 meter resolution...")
    z_coords = []
    i = 0
    total = (max_x - min_x + 1) * (max_y - min_y + 1)
    for x in range (min_x, max_x + 1):
        for y in range (min_y, max_y + 1):
            # Use KDTree to find the 4 nearest neighbors efficiently
            distances, indices = tree.query([x, y], k=4)
            
            # Build neighbour list in the expected format
            nearest = [(distances[j], x_array[indices[j]], y_array[indices[j]], z_array[indices[j]]) 
                       for j in range(4)]
            
            # interpolation
            interpolated = get_elevation(nearest, x, y)
            z_coords.append(interpolated)
            
            if i % 10000 == 0:
                print(f"Processed {i} / {total} points..., {(i/total)*100:.2f}%")
            i += 1
    
    # Prepare data for R16 file
    # From Terrain3D documentation:
    #   for heightmaps only. Values are scaled
    #   based on min and max heights and stored
    #   as 16-bit unsigned int. Can be read/written
    #   by Krita. Min/max heights and image dimensions
    #   are not stored in the file, so you must
    #   keep track of them elsewhere, such as
    #   in the filename.
    # https://terrain3d.readthedocs.io/en/latest/docs/import_export.html#supported-formats
    
    print("Preparing R16 data...")
    z_array = np.array(z_coords)
    z_min = z_array.min()
    z_max = z_array.max()
    print(f"Elevation range: min={z_min} max={z_max}")
    z_normalized = ((z_array - z_min) / (z_max - z_min) * 65535).astype(np.uint16)
    width = max_x - min_x + 1
    height = max_y - min_y + 1
    r16_data = z_normalized.tobytes()
    # Write R16 file
    file_name = f"{args.output_path_no_ext}_min{int(z_min)}_max{int(z_max)}_w{int(width)}_h{int(height)}.r16"
    print(f"Writing R16 file to {file_name}...")
    with open(file_name, 'wb') as r16_file:
        r16_file.write(r16_data)
    
    print(f"Saved terrain_3d file to {file_name} successfully.")


if __name__ == "__main__":
    main()