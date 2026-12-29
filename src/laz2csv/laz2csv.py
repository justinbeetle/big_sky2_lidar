#!/usr/bin/env python
""" TODO """

# Imports to support type annotations
from typing import Tuple, Union
import traceback

import geotiff
import laspy
import numpy as np
import utm
import trimesh


def main() -> None:
    laz_filename = "data/USGS_LPC_SD_Southwest_NRCS_SD_2018_D18_13TFJ030190.laz"
    tif_filename = "data/USGS_1M_13_x60y482_SD_Southwest_NRCS_SD_2018_D18.tif"
    laz_csv_filename = "data/laz_xyz.csv"
    tif_csv_filename = "data/tif_xyz.csv"

    # Corner coordinates for lot
    nw_corner_lat = 43.52039
    nw_corner_lon = -103.72338
    se_corner_lat = 43.51859
    se_corner_lon = -103.72213

    # Corner coordinates for larger area around lot
    #nw_corner_lat = 43.52102
    #nw_corner_lon = -103.7239
    #se_corner_lat = 43.51775
    #se_corner_lon = -103.7178

    # FUTURE: Update lat/lon coords from command line

    # FUTURE: Download files - fetch for coverage of lat/lon bounding box

    # laz to xyz csv - disabled since it is poluted by vegetation
    enable_laz = False
    if enable_laz:
        corner_coords = utm.from_latlon(nw_corner_lat, nw_corner_lon), utm.from_latlon(se_corner_lat, se_corner_lon)
        min_x, max_x = sorted(coord[0] for coord in corner_coords)
        min_y, max_y = sorted(coord[1] for coord in corner_coords)
        with open(laz_csv_filename, "w") as csv_file:
            with laspy.open(laz_filename) as las_reader:
                for points in las_reader.chunk_iterator(2**16):
                    x, y = points.x.copy(), points.y.copy()
                    mask = (min_x <= x) & (x <= max_x) & (min_y <= y) & (y <= max_y)
                    for point in points[mask]:
                        point_x = point.array[0] * point.scales[0]
                        point_y = point.array[1] * point.scales[1]
                        point_z = point.array[2] * point.scales[2]
                        csv_file.write(f"{point_x},{point_y},{point_z}\n")  # meters

    # geotiff to xyz csv
    with open(tif_csv_filename, "w") as csv_file:
        geo_tiff = geotiff.GeoTiff(tif_filename)
        points = geo_tiff.read_box([(nw_corner_lon, nw_corner_lat), (se_corner_lon, se_corner_lat)])
        points = np.flip(points, axis=0)

        min_z = points.min()
        max_z = points.max()
        # print(f"min_z={min_z}")
        print(f"Z range={max_z - min_z}")

        for y, x_points in enumerate(points):
            for x, z in enumerate(x_points):
                csv_file.write(f"{x},{y},{z-min_z}\n")  # meters

        # Generate model for 3d printing - code courtesy of Google AI Mode seach
        H, W = points.shape
        X, Y = np.meshgrid(np.arange(W, dtype=float), np.arange(H, dtype=float))

        # Solid base 5 units below lowest point
        base_z = points.min() - 5.0

        # Stack top and bottom vertices
        top = np.column_stack([X.ravel(), Y.ravel(), points.ravel()])
        bot = np.column_stack([X.ravel(), Y.ravel(), np.full(points.size, base_z)])
        vertices = np.vstack([top, bot])

        # Vectorized grid triangulation (fast, no Python loops)
        r, c = np.meshgrid(np.arange(H - 1), np.arange(W - 1), indexing='ij')
        v0 = r * W + c
        v1 = v0 + 1
        v2 = v0 + W
        v3 = v2 + 1
        off = H * W

        top_faces = np.vstack([
            np.column_stack([v0.ravel(), v1.ravel(), v2.ravel()]),
            np.column_stack([v1.ravel(), v3.ravel(), v2.ravel()])
        ])
        bot_faces = np.vstack([
            np.column_stack([v0.ravel() + off, v2.ravel() + off, v1.ravel() + off]),
            np.column_stack([v1.ravel() + off, v2.ravel() + off, v3.ravel() + off])
        ])

        # Stitch perimeter walls
        wall_faces = []
        for edge in [
            np.arange(W),                              # Front
            np.arange((H - 1) * W, H * W)[::-1],       # Back
            np.arange(0, H * W, W)[::-1],              # Left
            np.arange(W - 1, H * W, W)                 # Right
        ]:
            a, b = edge[:-1], edge[1:]
            wall_faces.append(np.column_stack([a, a + off, b]))
            wall_faces.append(np.column_stack([b, a + off, b + off]))

        faces = np.vstack([top_faces, bot_faces, *wall_faces])
        mesh = trimesh.Trimesh(vertices=vertices, faces=faces)
        mesh.fix_normals()
        mesh.export("data/3d_terrain_model.stl")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()