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


def get_upscaled_data(elevation_data, width: int, height: int, scale_factor: int):
    upscaled_data = []
    new_width = width * scale_factor
    new_height = height * scale_factor
    for i in range(new_width * new_height):
        x = i % new_width
        y = i // new_width
        
        origin_x = x // scale_factor
        origin_y = y // scale_factor
        origin_x_p1 = min(origin_x + 1, width - 1)
        origin_y_p1 = min(origin_y + 1, height - 1)
        
        if origin_x == origin_x_p1 and origin_y == origin_y_p1:
            # we are in the corner, just pick the top left point.
            upscaled_data.append(elevation_data[origin_y * width + origin_x])
        elif origin_x == origin_x_p1:
            # vertical interpolation
            top = elevation_data[origin_y * width + origin_x]
            bottom = elevation_data[origin_y_p1 * width + origin_x]
            factor = (y % scale_factor) / scale_factor
            value = int(top + (bottom - top) * factor)
            upscaled_data.append(value)
        elif origin_y == origin_y_p1:
            # horizontal interpolation
            left = elevation_data[origin_y * width + origin_x]
            right = elevation_data[origin_y * width + origin_x_p1]
            factor = (x % scale_factor) / scale_factor
            value = int(left + (right - left) * factor)
            upscaled_data.append(value)
        else:
            # bilinear interpolation
            top_left = elevation_data[origin_y * width + origin_x]
            top_right = elevation_data[origin_y * width + origin_x_p1]
            bottom_left = elevation_data[origin_y_p1 * width + origin_x]
            bottom_right = elevation_data[origin_y_p1 * width + origin_x_p1]
            
            factor_x = (x % scale_factor) / scale_factor
            factor_y = (y % scale_factor) / scale_factor
            
            top = top_left + (top_right - top_left) * factor_x
            bottom = bottom_left + (bottom_right - bottom_left) * factor_x
            value = int(top + (bottom - top) * factor_y)
            upscaled_data.append(value)
        
        if i % 10000 == 0:
            print(f"Upscaled {i}/{new_width * new_height} points...", end="\r")

    return upscaled_data
            

def main():
    # We take a R16 file and a scaling >1 and add missing pixels using linear interpolation.
    parser = argparse.ArgumentParser(description="Upscale a R16 elevation file by a given factor using linear interpolation.")
    parser.add_argument("input_file", help="Path to the input R16 elevation file.")
    parser.add_argument("width", type=int, help="Width of the original elevation data grid.")
    parser.add_argument("height", type=int, help="Height of the original elevation data grid")
    parser.add_argument("scale_factor", type=int, help="Scaling factor (integer > 1).")
    args = parser.parse_args()
    
    input_file = args.input_file
    scale_factor = args.scale_factor
    width = args.width
    height = args.height
    
    if scale_factor <= 1:
        print("Scale factor must be an integer greater than 1.")
        return
    
    if not input_file.lower().endswith(".r16"):
        print("Input file must be a .r16 file.")
        return
    
    if not os.path.isfile(input_file):
        print(f"Input file '{input_file}' does not exist.")
        return
    
    print(f"Reading elevation data from {input_file}...")
    elevation_data = []
    with open(input_file, "rb") as f:
        while True:
            bytes_read = f.read(2)
            if not bytes_read:
                break
            elevation = int.from_bytes(bytes_read, byteorder='big', signed=False)
            elevation_data.append(elevation)
    
    if len(elevation_data) != args.width * args.height:
        print(f"Error: Expected {args.width * args.height} elevation points, but got {len(elevation_data)}.")
    else:
        print(f"Upscaling elevation data by a factor of {scale_factor}...")
        upscaled_data = get_upscaled_data(elevation_data, width, height, scale_factor)
        output_file = input_file[:-4] + f"_@{scale_factor}x.r16"
        output_data = bytearray()
        print(f"Writing upscaled elevation data to {output_file}...")
        for elevation in upscaled_data:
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
        
        # delete if exists
        if os.path.exists(output_file):
            os.remove(output_file)
        
        with open(output_file, "wb") as f:
            f.write(output_data)
                
        print(f"Upscaled elevation data saved to {output_file}")

    
    
if __name__ == "__main__":
    main()