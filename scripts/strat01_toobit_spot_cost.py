#!/usr/bin/env python3
"""Offline spot book validation CLI. Does not connect to Toobit or any endpoint."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from arz.toobit_spot_evidence import assess, strict_json, MAX_JSON


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--evidence",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    with a.evidence.open("r",encoding="utf-8") as f:raw=f.read(MAX_JSON+1)
    result=assess(strict_json(raw))
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")

if __name__=="__main__":main()
