# Optional SUMO / TraCI Traffic Layer

As specified in Part 8.4 of the architecture:
- The MVP runs the route-following geodesic GPS simulator (`services/gps-simulator/gps_simulator.py`) and segment-based traffic simulator (`backend/app/services/simulation_manager.py`, `services/traffic-simulator/`) so the full platform runs without external SUMO installation.
- To enable microscopic traffic simulation via Eclipse SUMO + TraCI:
  1. Convert the Mysuru OSM extract using `netconvert --osm-files data/osm/mysuru.osm -o infrastructure/sumo/mysuru.net.xml`.
  2. Generate demand trips with `randomTrips.py` and configure `infrastructure/sumo/mysuru.sumocfg`.
  3. Start the optional Docker profile: `docker compose --profile sumo up -d`.
  4. Connect a TraCI Python bridge to emit vehicle speeds into `POST /api/telemetry/gps`.
