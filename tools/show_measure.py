"""Print a measure_side.py JSON result as a table. Usage: python tools/show_measure.py <json>"""
import json, sys
d = json.load(open(sys.argv[1]))
print("roof:", d["roof_method"], "y =", d["roof_y_px"], "| wheels [x,y,r]:", d["wheels_px_[x,y,r]"], "| fit points:", d["wheel_fit_points"])
print("method check on blockout (measured vs exact px):")
for k, v in d["method_check_blockout_[measured,exact]"].items():
    print(f"  {k:20} {v[0]:8.1f} {v[1]:8.1f}  ({(v[0]-v[1])/v[1]*100:+.2f} %)")
print(f"{'metric':30} {'blockout':>9} {'concept':>9} {'drift %':>8}")
for k, v in d["table"].items():
    print(f"{k:30} {v['blockout']:9.4f} {v['concept']:9.4f} {v['drift_pct']:+8.2f} {'OVER' if v['over_limit'] else ''}")
