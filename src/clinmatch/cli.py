import argparse, json
from pathlib import Path
from .pipeline import run_pipeline

def main():
    parser=argparse.ArgumentParser(description="ClinMatch synthetic clinical-trial prescreening research workflow")
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("demo")
    b=sub.add_parser("benchmark"); b.add_argument("--output",default="reports/benchmark.json")
    args=parser.parse_args(); result=run_pipeline()
    if args.command=="demo": print(json.dumps(result,indent=2))
    else:
        path=Path(args.output); path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8"); print(f"Exported {result['candidate_evaluations']} evaluations to {path}")
if __name__=="__main__": main()
