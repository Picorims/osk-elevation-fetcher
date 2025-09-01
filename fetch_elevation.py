# Open Street Kart is an arcade kart game where you race in real life areas reconstructed from Open Street Map.
# This file is part of the Open Street Kart track building workflow.
# Copyright (c) 2025 Charly Schmidt aka Picorims<picorims.contact@gmail.com> and Open Street Kart contributors

# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.


import argparse
import requests
import csv

elevation_record = {}
ENDPOINT = "http://localhost:5000/v1/"

def fetch_elevation(chunk, dataset):
    url = f"{ENDPOINT}/{dataset}" # https://www.opentopodata.org/api/ (POST request)
    data = {
        "locations": "|".join([f"{lat},{lon}" for lat, lon in chunk]),
    }
    try:
        response = requests.post(url, data, verify=False)
        response.raise_for_status()
        data = response.json()
        if 'results' in data and data['results'] and len(data['results']) > 0:
            for i, (latitude, longitude) in enumerate(chunk):
                if i < len(data['results']):
                    elevation = data['results'][i].get('elevation')
                    elevation_record[(latitude, longitude)] = elevation
        else:
            print(f"No elevation data found for {latitude}, {longitude}")
            elevation_record[(latitude, longitude)] = None
    except requests.RequestException as e:
        print(f"Error fetching elevation for {latitude}, {longitude}: {e}")
        print(response.json())
        elevation_record[(latitude, longitude)] = None

def main():
    # args
    parser = argparse.ArgumentParser(description="Fetch elevation data for a given location.")
    parser.add_argument("latitude_sw", type=float, help="Latitude of the South West BBox location")
    parser.add_argument("longitude_sw", type=float, help="Longitude of the South West BBox location")
    parser.add_argument("latitude_ne", type=float, help="Latitude of the North East BBox location")
    parser.add_argument("longitude_ne", type=float, help="Longitude of the North East BBox location")
    parser.add_argument("output_file", type=str, help="Path to the output file where elevation data will be saved")
    parser.add_argument("dataset", type=str, help="Dataset to use for fetching elevation data (e.g., 'aster30m')")
    parser.add_argument("resolution_meters", type=int, help="Resolution in meters for the elevation data")
    args = parser.parse_args()
    
    degrees_step = args.resolution_meters / 111320  # Convert meters to degrees (approximate)
    print(f"Using a step of {degrees_step} degrees for latitude and longitude based on resolution {args.resolution_meters} meters.")
    current_lat = args.latitude_sw
    current_lon = args.longitude_sw
    count_estimate = int(
        ((args.latitude_ne - args.latitude_sw) / degrees_step) *
        ((args.longitude_ne - args.longitude_sw) / degrees_step)
    )
    current_count = 0
    
    chunk_size = 100 # locations per request
    chunk = []
    
    print("starting...")
    print(f"Estimated number of locations to process: {count_estimate}, progress notified every 1000 locations.")
    while current_lat <= args.latitude_ne:
        current_lon = args.longitude_sw
        while current_lon <= args.longitude_ne:
            chunk.append((current_lat, current_lon))
            if len(chunk) >= chunk_size:
                elevation = fetch_elevation(chunk, args.dataset)
                chunk.clear()
            current_lon += degrees_step
            current_count += 1
            if current_count % 1000 == 0:
                print(f"Processed {current_count} locations out of an estimated {count_estimate}.")
        current_lat += degrees_step
    print(f"Processing remaining locations ({len(chunk)})...")
    print(current_count)
    if len(chunk) > 0:
        fetch_elevation(chunk, args.dataset)
                
    # save to tsv
    print("saving...")
    with open(args.output_file, 'w') as file:
        writer = csv.writer(file, delimiter='\t', lineterminator='\n')
        for (lat, lon), elevation in elevation_record.items():
            writer.writerow([lat, lon, elevation])
            
    print("done.")

if __name__ == "__main__":
    main()