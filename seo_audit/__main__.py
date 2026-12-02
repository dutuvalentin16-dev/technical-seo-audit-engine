import argparse,json
from pathlib import Path
from .engine import audit,HTTPFetcher
from .report import public_demo,write_report,compare

def main():
    p=argparse.ArgumentParser(description='Bounded technical SEO audit, run locally. Only crawl sites you are authorized to audit.')
    sub=p.add_subparsers(dest='command',required=True)
    d=sub.add_parser('demo');d.add_argument('--output',type=Path,default=Path('docs'))
    c=sub.add_parser('crawl');c.add_argument('url');c.add_argument('--output',type=Path,default=Path('reports/latest'));c.add_argument('--max-pages',type=int,default=100);c.add_argument('--max-depth',type=int,default=5);c.add_argument('--delay',type=float,default=1);c.add_argument('--authorized',action='store_true',required=True,help='Confirm you have permission to crawl')
    x=sub.add_parser('compare');x.add_argument('before',type=Path);x.add_argument('after',type=Path)
    args=p.parse_args()
    if args.command=='demo': report=public_demo(args.output)
    elif args.command=='crawl':
        root=Path(__file__).resolve().parents[1]; out=args.output.resolve()
        if (out==root or root in out.parents) and not (out==root/'reports' or root/'reports' in out.parents): p.error('Within the repository, real-site reports may only be written into the ignored reports/ directory')
        report=audit(args.url,HTTPFetcher(args.delay),args.max_pages,args.max_depth);write_report(report,out)
    else:
        print(json.dumps(compare(json.loads(args.before.read_text()),json.loads(args.after.read_text())),indent=2));return
    print(json.dumps(report['summary'],indent=2))
if __name__=='__main__':main()
