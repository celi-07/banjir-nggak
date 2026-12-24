package com.whiteeorangee.banjir.data;

import java.util.OptionalInt;

/** Finds the kelurahan or regency that contains a point. */
public class Borders {

    private static final double SCALE = 100_000;
    /** Regency borders are simplified, so a point up to about 3 km outside still belongs to the nearest one. */
    private static final double NEAR = 3_000;

    private record Shape(int[][][] rings, int minX, int minY, int maxX, int maxY) {

        static Shape of(int[][][] rings) {
            int minX = Integer.MAX_VALUE, minY = Integer.MAX_VALUE, maxX = Integer.MIN_VALUE, maxY = Integer.MIN_VALUE;
            for (int[][] ring : rings) {
                for (int[] p : ring) {
                    minX = Math.min(minX, p[0]);
                    maxX = Math.max(maxX, p[0]);
                    minY = Math.min(minY, p[1]);
                    maxY = Math.max(maxY, p[1]);
                }
            }
            return new Shape(rings, minX, minY, maxX, maxY);
        }

        double size() {
            return (double) (maxX - minX) * (maxY - minY);
        }

        boolean isNear(double x, double y, double margin) {
            return x >= minX - margin && x <= maxX + margin && y >= minY - margin && y <= maxY + margin;
        }

        double distance(double x, double y) {
            double best = Double.MAX_VALUE;
            for (int[][] ring : rings) {
                int[] a = ring[ring.length - 1];
                for (int[] b : ring) {
                    double dx = b[0] - a[0], dy = b[1] - a[1], length = dx * dx + dy * dy;
                    double t = length == 0 ? 0 : Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / length));
                    best = Math.min(best, Math.hypot(x - a[0] - t * dx, y - a[1] - t * dy));
                    a = b;
                }
            }
            return best;
        }

        boolean contains(double x, double y) {
            if (!isNear(x, y, 0)) {
                return false;
            }
            boolean inside = false;
            for (int[][] ring : rings) {
                int[] b = ring[ring.length - 1];
                for (int[] a : ring) {
                    if ((a[1] > y) != (b[1] > y) && x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]) {
                        inside = !inside;
                    }
                    b = a;
                }
            }
            return inside;
        }
    }

    private final Shape[] shapes;
    private final boolean[] coarse;

    public Borders(Dataset dataset) {
        shapes = dataset.areas().stream().map(a -> Shape.of(a.rings())).toArray(Shape[]::new);
        coarse = new boolean[shapes.length];
        for (int i = 0; i < coarse.length; i++) {
            coarse[i] = dataset.areas().get(i).kind().equals("regency");
        }
    }

    /** The id is the position in the dataset, which is also area.id in the database. */
    public OptionalInt areaAt(double lat, double lon) {
        double x = lon * SCALE, y = lat * SCALE;
        // A city can lie inside a regency, and borders are stored without holes, so the smallest match wins.
        int smallest = -1;
        for (int i = 0; i < shapes.length; i++) {
            if (shapes[i].contains(x, y) && (smallest < 0 || shapes[i].size() < shapes[smallest].size())) {
                smallest = i;
            }
        }
        if (smallest >= 0) {
            return OptionalInt.of(smallest);
        }
        int nearest = -1;
        double best = NEAR;
        for (int i = 0; i < shapes.length; i++) {
            if (coarse[i] && shapes[i].isNear(x, y, best)) {
                double distance = shapes[i].distance(x, y);
                if (distance < best) {
                    best = distance;
                    nearest = i;
                }
            }
        }
        return nearest < 0 ? OptionalInt.empty() : OptionalInt.of(nearest);
    }
}
