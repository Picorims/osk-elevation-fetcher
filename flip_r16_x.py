# Open Street Kart is an arcade kart game where you race in real life areas reconstructed from Open Street Map.
# This file is part of the Open Street Kart track building workflow.
# Copyright (c) 2025-2026 Charly Schmidt aka Picorims<picorims.contact@gmail.com> and Open Street Kart contributors

# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import argparse
import os

# https://stackoverflow.com/questions/20955543/python-writing-binary
def split_number (num):
    lst = []
    while num > 0:
        lst.append(num & 0xFF)
        num >>= 8
    return lst[::-1]


def main():
    parser = argparse.ArgumentParser(description="Flip the r16 file horizontally.")
    parser.add_argument("elevation_file", help="Path to the binary elevation data file.")
    parser.add_argument("width", type=int, help="Width of the elevation data grid.")
    parser.add_argument("height", type=int, help="Height of the elevation data grid.")
    args = parser.parse_args()
    if not os.path.exists(args.elevation_file):
        print(f"Elevation file '{args.elevation_file}' does not exist.")
        return
    elevation_data = []
    with open(args.elevation_file, "rb") as f:
        while True:
            bytes_read = f.read(2)
            if not bytes_read:
                break
            elevation = int.from_bytes(bytes_read, byteorder='big', signed=False)
            elevation_data.append(elevation)
    
    if len(elevation_data) == 0:
        print("No elevation data found.")
        return
    if len(elevation_data) != args.width * args.height:
        print(f"Error: Expected {args.width * args.height} elevation points, but got {len(elevation_data)}.")
        return
    
    flipped_data = []
    for y in range(args.height):
        for x in range(args.width):
            flipped_x = args.width - 1 - x
            flipped_index = y * args.width + flipped_x
            flipped_data.append(elevation_data[flipped_index])
    
    output_file = args.elevation_file[:-4] + "_flipped.r16"
    output_data = bytearray()
    print(f"Writing flipped elevation data to {output_file}...")
    for elevation in flipped_data:
        ints = split_number(int(elevation))
        if len(ints) == 0:
            output_data.extend([0, 0])
        elif len(ints) == 1:
            output_data.extend([0, ints[0]])
        elif len(ints) == 2:
            output_data.extend(ints)
        else:
            print(f"Warning: elevation value too large: {elevation}, setting to 0.")
            output_data.extend([0, 0])


    if os.path.exists(output_file):
        os.remove(output_file)
    with open(output_file, "wb") as f:
        f.write(output_data)
        
    print(f"Flipped elevation data saved to {output_file}")
    
    
if __name__ == "__main__":
    main()