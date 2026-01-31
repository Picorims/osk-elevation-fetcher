# Open Street Kart is an arcade kart game where you race in real life areas reconstructed from Open Street Map.
# This file is part of the Open Street Kart track building workflow.
# Copyright (c) 2025-2026 Charly Schmidt aka Picorims<picorims.contact@gmail.com> and Open Street Kart contributors

# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import argparse
import os
import json
import math

def lat_lon_to_meters(latitude, longitude):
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
	lat_rad = math.radians(latitude)
	return (111320 * latitude, (40075000 * math.cos(lat_rad) / 360) * longitude)

def get_coords_3d(coord_2d, elevation_data, width, height, lat_lon_sw_meters, resolution_meters):
    lon = coord_2d[0]
    lat = coord_2d[1]
    lat_meters, lon_meters = lat_lon_to_meters(lat, lon)
    rel_x = lon_meters - lat_lon_sw_meters[1]
    rel_y = lat_meters - lat_lon_sw_meters[0]
    
    # find corresponding elevation
    grid_x = int(rel_x / resolution_meters)
    grid_y = int(rel_y / resolution_meters)
    if grid_x < 0 or grid_x >= width or grid_y < 0 or grid_y >= height:
        elevation = 0
    else:
        index = grid_y * width + grid_x
        elevation = elevation_data[index]
    
    return [rel_x, elevation, rel_y]
    

def main():
    parser = argparse.ArgumentParser(description="Convert a geojson file with 2D lat/lon coordinates to 3D Godot coordinates. coordinates are in meters relative to the SW corner, elevation is copied as-is.")
    parser.add_argument("geojson_file", help="Path to the input geojson file with 2D lat/lon coordinates.")
    parser.add_argument("flipped_elevation_file", help="Path to the binary flipped elevation data file.")
    parser.add_argument("width", type=int, help="Width of the elevation data grid.")
    parser.add_argument("height", type=int, help="Height of the elevation data grid.")
    parser.add_argument("lat_sw", type=float, help="Latitude of the SW corner of the elevation grid.")
    parser.add_argument("lon_sw", type=float, help="Longitude of the SW corner of the elevation grid.")
    parser.add_argument("resolution_meters", type=float, help="Resolution of each elevation grid cell in meters.")
    
    args = parser.parse_args()
    if not os.path.exists(args.geojson_file):
        print(f"GeoJSON file '{args.geojson_file}' does not exist.")
        return
    if not os.path.exists(args.flipped_elevation_file):
        print(f"Elevation file '{args.flipped_elevation_file}' does not exist.")
        return
    
    # read heightmap
    elevation_data = []
    with open(args.flipped_elevation_file, "rb") as f:
        while True:
            bytes_read = f.read(2)
            if not bytes_read:
                break
            elevation = int.from_bytes(bytes_read, byteorder='big', signed=False)
            elevation_data.append(elevation)
    if len(elevation_data) != args.width * args.height:
        print(f"Error: Expected {args.width * args.height} elevation points, but got {len(elevation_data)}.")
        return
    
    # read json
    geojson_data = {}
    with open(args.geojson_file, "r", encoding="utf-8") as f:
        geojson_data = json.load(f)
    features = geojson_data.get("features", [])
    if not features:
        print("No features found in the GeoJSON file.")
        return
    print(f"Processing {len(features)} features...")
    
    # convert coordinates
    count = 0
    sw_meters = lat_lon_to_meters(args.lat_sw, args.lon_sw)
    for feature in features:
        geometry = feature.get("geometry", {})
        coords = geometry.get("coordinates", [])
        if not coords:
            continue
        type_geom = geometry.get("type", "")
        
        if type_geom == "Point":
            coord_3d = get_coords_3d(coords, elevation_data, args.width, args.height, sw_meters, args.resolution_meters)
            geometry["coordinates"] = coord_3d
        elif type_geom in ["LineString", "MultiPoint"]:
            coords_3d = []
            for coord in coords:
                if not isinstance(coord, list) or len(coord) < 2:
                    print(f"Invalid coordinate format: {coord}")
                    continue
                coord_3d = get_coords_3d(coord, elevation_data, args.width, args.height, sw_meters, args.resolution_meters)
                coords_3d.append(coord_3d)
            geometry["coordinates"] = coords_3d
        elif type_geom in ["Polygon", "MultiLineString"]:
            coords_3d = []
            for ring in coords:
                ring_3d = []
                for coord in ring:
                    if not isinstance(coord, list) or len(coord) < 2:
                        print(f"Invalid coordinate format: {coord}")
                        continue
                    coord_3d = get_coords_3d(coord, elevation_data, args.width, args.height, sw_meters, args.resolution_meters)
                    ring_3d.append(coord_3d)
                coords_3d.append(ring_3d)
            geometry["coordinates"] = coords_3d
        elif type_geom == "MultiPolygon":
            coords_3d = []
            for polygon in coords:
                polygon_3d = []
                for ring in polygon:
                    ring_3d = []
                    for coord in ring:
                        if not isinstance(coord, list) or len(coord) < 2:
                            print(f"Invalid coordinate format: {coord}")
                            continue
                        coord_3d = get_coords_3d(coord, elevation_data, args.width, args.height, sw_meters, args.resolution_meters)
                        ring_3d.append(coord_3d)
                    polygon_3d.append(ring_3d)
                coords_3d.append(polygon_3d)
            geometry["coordinates"] = coords_3d
        count += 1
        if count % 100 == 0:
            print(f"Processed {count}/{len(features)} features...", end="\r")
    
    # write output
    output_file = args.geojson_file[:-8] + "_3d.geojson"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(geojson_data, f, indent=2)
        
    print(f"3D GeoJSON saved to {output_file}")
    
    
if __name__ == "__main__":
    main()