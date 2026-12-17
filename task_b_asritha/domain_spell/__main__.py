import argparse, json
from . import correct_text
p=argparse.ArgumentParser(description="Offline domain-aware spell checker (Task B)")
p.add_argument("text")
p.add_argument("--domain", choices=["auto","healthcare","software","general","mixed"],default="auto")
p.add_argument("--strategy", choices=["general","adaptive"],default="adaptive")
p.add_argument("--threshold",type=float,default=.70)
a=p.parse_args()
print(json.dumps(correct_text(a.text,a.domain,a.strategy,a.threshold),indent=2))
