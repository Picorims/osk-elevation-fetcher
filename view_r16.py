# Open Street Kart is an arcade kart game where you race in real life areas reconstructed from Open Street Map.
# This file is part of the Open Street Kart track building workflow.
# Copyright (c) 2025-2026 Charly Schmidt aka Picorims<picorims.contact@gmail.com> and Open Street Kart contributors

# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import matplotlib as mpl
import matplotlib.pyplot as plt

def view_elevation(elevation_data, width, height, output_file):
    """Visualize elevation data as a grayscale image and save to output_file"""
    # Convert elevation data to a 2D array
    elevation_array = []
    for y in range(height):
        row = []
        for x in range(width):
            row.append(elevation_data[y * width + x])
        elevation_array.append(row)
    
    # Create a grayscale colormap
    cmap = mpl.cm.get_cmap('gray')
    
    # Normalize elevation data for better contrast
    norm = mpl.colors.Normalize(vmin=min(elevation_data), vmax=max(elevation_data))
    
    plt.imshow(elevation_array, cmap=cmap, norm=norm)
    plt.colorbar(label='Elevation (m)')
    plt.title('Elevation Map')
    plt.xlabel('X Coordinate')
    plt.ylabel('Y Coordinate')
    
    plt.savefig(output_file)
    plt.close()
    
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Visualize elevation data as a grayscale image.")
    parser.add_argument("elevation_file", help="Path to the binary elevation data file.")
    parser.add_argument("width", type=int, help="Width of the elevation data grid.")
    parser.add_argument("height", type=int, help="Height of the elevation data grid.")
    parser.add_argument("output_file", help="Path to save the output image file.")
    
    args = parser.parse_args()
    
    # Read elevation data from binary file
    elevation_data = []
    with open(args.elevation_file, "rb") as f:
        while True:
            bytes_read = f.read(2)
            if not bytes_read:
                break
            elevation = int.from_bytes(bytes_read, byteorder='big', signed=False)
            elevation_data.append(elevation)
    
    if len(elevation_data) != args.width * args.height:
        print(f"Error: Expected {args.width * args.height} elevation points, but got {len(elevation_data)}.")
    else:
        view_elevation(elevation_data, args.width, args.height, args.output_file)
        print(f"Elevation image saved to {args.output_file}")