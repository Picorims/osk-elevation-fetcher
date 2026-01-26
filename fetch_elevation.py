# Open Street Kart is an arcade kart game where you race in real life areas reconstructed from Open Street Map.
# This file is part of the Open Street Kart track building workflow.
# Copyright (c) 2025-2026 Charly Schmidt aka Picorims<picorims.contact@gmail.com> and Open Street Kart contributors

# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.


import argparse
import math
import os
import requests
import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

# each elevation is encoded on two bytes (16 bits unsigned int)
elevation_record = {}
ENDPOINT = "http://localhost:5000/v1/"
session = requests.Session() # Using a session is faster, as it can handle pooling.

# https://stackoverflow.com/questions/20955543/python-writing-binary
def split_number (num):
    lst = []
    while num > 0:
        lst.append(num & 0xFF)
        num >>= 8
    return lst[::-1]

def fetch_elevation(chunk, dataset):
    """Fetch elevation and return a dict of results (thread-safe return instead of global mutation)"""
    url = f"{ENDPOINT}/{dataset}" # https://www.opentopodata.org/api/ (POST request)
    data = {
        "locations": "|".join([f"{lat},{lon}" for lat, lon in chunk]),
    }
    results = {}
    try:
        response = session.post(url, data, verify=False)
        response.raise_for_status()
        data = response.json()
        if 'results' in data and data['results'] and len(data['results']) > 0:
            for i, (latitude, longitude) in enumerate(chunk):
                if i < len(data['results']):
                    elevation = data['results'][i].get('elevation')
                    results[(latitude, longitude)] = elevation
        else:
            print(f"No elevation data found for chunk")
            for (latitude, longitude) in chunk:
                results[(latitude, longitude)] = 0
            
    except requests.RequestException as e:
        print(f"Error fetching elevation for chunk: {e}")
        for (latitude, longitude) in chunk:
            results[(latitude, longitude)] = 0
    
    return results
        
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
def meters_to_lat_lon(meters_lat, meters_lon):
    lat = meters_lat / 111320
    lat_rad = math.radians(lat)
    lon = meters_lon / (40075000 * math.cos(lat_rad) / 360)
    return (lat, lon)



def main():
    # args
    parser = argparse.ArgumentParser(description="Fetch elevation data for a given location.")
    parser.add_argument("latitude_sw", type=float, help="Latitude of the South West BBox location")
    parser.add_argument("longitude_sw", type=float, help="Longitude of the South West BBox location")
    parser.add_argument("latitude_ne", type=float, help="Latitude of the North East BBox location")
    parser.add_argument("longitude_ne", type=float, help="Longitude of the North East BBox location")
    parser.add_argument("dataset", type=str, help="Dataset to use for fetching elevation data (e.g., 'aster30m')")
    parser.add_argument("resolution_meters", type=int, help="Resolution in meters for the elevation data")
    args = parser.parse_args()
    
    
    meters_lat_lon_sw = lat_lon_to_meters(args.latitude_sw, args.longitude_sw)
    meters_lat_lon_ne = lat_lon_to_meters(args.latitude_ne, args.longitude_ne)
    resolution_meters = args.resolution_meters
    img_width = int(math.floor((meters_lat_lon_ne[1] - meters_lat_lon_sw[1]) / resolution_meters)) + 1
    img_height = int(math.floor((meters_lat_lon_ne[0] - meters_lat_lon_sw[0]) / resolution_meters)) + 1

    
    # Pre-generate all coordinates
    print("Generating coordinates...")
    all_coords = []
    current_lat_meters = meters_lat_lon_sw[0]
    while current_lat_meters <= meters_lat_lon_ne[0]:
        current_lon_meters = meters_lat_lon_sw[1]
        while current_lon_meters <= meters_lat_lon_ne[1]:
            all_coords.append(meters_to_lat_lon(current_lat_meters, current_lon_meters))
            current_lon_meters += resolution_meters
        current_lat_meters += resolution_meters
    
    print(f"Total locations to process: {len(all_coords)}")
    print(f"Image dimensions will be approximately: {img_width} x {img_height} pixels")
    
    # Split into chunks
    chunk_size = 1000
    chunks = [all_coords[i:i + chunk_size] for i in range(0, len(all_coords), chunk_size)]
    print(f"Split into {len(chunks)} chunks of up to {chunk_size} locations each")
    
    # Parallel fetching
    max_workers = 4  # Adjust based on the server's capacity
    start_time = datetime.datetime.now()
    completed = 0
    
    print(f"Fetching elevation data with {max_workers} parallel workers...")
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_chunk = {
            # key: Future, value: chunk
            executor.submit(fetch_elevation, chunk, args.dataset): chunk 
            for chunk in chunks
        }
        
        # Collect results as they complete
        for future in as_completed(future_to_chunk):
            result = future.result()
            elevation_record.update(result)  # Merge results into global dict
            completed += 1
            
            # Progress logging
            elapsed = (datetime.datetime.now() - start_time).total_seconds()
            if completed % 5 == 0 or completed == len(chunks):
                remaining = (elapsed / completed) * (len(chunks) - completed)
                print(f"Completed {completed}/{len(chunks)} chunks. "
                      f"Approx. time left: {datetime.timedelta(seconds=int(remaining))}")
    
    print(f"Fetched {len(elevation_record)} elevation points")
                
    # save to r16 file
    if not os.path.exists("out"):
        os.makedirs("out")
    
    print("Saving...")
    
    # Build elevation array in correct order from all_coords
    elevation_array = bytearray()
    for coord in all_coords:
        elevation = elevation_record.get(coord, 0)
        if elevation is None or elevation < 0:
            elevation = 0
        ints = split_number(int(elevation))
        if len(ints) == 0:
            elevation_array.extend([0, 0])
        elif len(ints) == 1:
            elevation_array.extend([0, ints[0]])
        elif len(ints) == 2:
            elevation_array.extend(ints)
        else:
            print(f"Warning: elevation value too large: {elevation}, setting to 0.")
            elevation_array.extend([0, 0])
    
    output_path = os.path.join("out", f"elevation_{args.latitude_sw}_{args.longitude_sw}_{args.latitude_ne}_{args.longitude_ne}_{args.resolution_meters}m_{img_width}w_{img_height}h.r16")
    with open(output_path, 'wb') as file:
        file.write(elevation_array)
            
    print("Done.")

if __name__ == "__main__":
    main()