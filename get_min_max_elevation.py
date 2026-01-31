# Open Street Kart is an arcade kart game where you race in real life areas reconstructed from Open Street Map.
# This file is part of the Open Street Kart track building workflow.
# Copyright (c) 2025-2026 Charly Schmidt aka Picorims<picorims.contact@gmail.com> and Open Street Kart contributors

# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import argparse
import os

def main():
    parser = argparse.ArgumentParser(description="Get min and max elevation from a binary elevation data file.")
    parser.add_argument("elevation_file", help="Path to the binary elevation data file.")
    
    args = parser.parse_args()
    if not os.path.exists(args.elevation_file):
        print(f"Elevation file '{args.elevation_file}' does not exist.")
        return
    
    elevations = []
    with open(args.elevation_file, "rb") as f:
        while True:
            bytes_read = f.read(2)
            if not bytes_read:
                break
            elevation = int.from_bytes(bytes_read, byteorder='big', signed=False)
            elevations.append(elevation)
    
    output_file = args.elevation_file[:-4] + "_min_max.txt"
    output_text = f"Min Elevation: {min(elevations)}\nMax Elevation: {max(elevations)}\n"
    
    if os.path.exists(output_file):
        os.remove(output_file)
    with open(output_file, "w") as f:
        f.write(output_text)
        
    print(f"Min and max elevation saved to {output_file}")
    
if __name__ == "__main__":
    main()