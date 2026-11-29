#!/usr/bin/env python3
"""Small dependency-free CSS selector specificity and repetition analyzer."""
import argparse, collections, json, re, sys
from pathlib import Path

def split_selectors(text):
    out=[]; start=0; depth=0; quote=None
    for i,ch in enumerate(text):
        if quote:
            if ch==quote and (i==0 or text[i-1]!="\\"): quote=None
        elif ch in "'\"": quote=ch
        elif ch in "([": depth+=1
        elif ch in ")]": depth=max(0,depth-1)
        elif ch=="," and depth==0: out.append(text[start:i].strip()); start=i+1
    out.append(text[start:].strip())
    return [x for x in out if x]

def specificity(selector):
    s=re.sub(r"/\*.*?\*/","",selector,flags=re.S)
    extra=(0,0,0)
    def take_function(match):
        nonlocal extra
        name=match.group(1); body=match.group(2)
        if name=="where": return " "
        candidates=[specificity(x) for x in split_selectors(body)]
        if candidates:
            best=max(candidates)
            extra=tuple(a+b for a,b in zip(extra,best))
        return " "
    s=re.sub(r":(is|not|has|where)\(([^()]*)\)",take_function,s)
    ids=len(re.findall(r"#[\\w-]+",s))
    classes=len(re.findall(r"\\.[\\w-]+|\\[[^\\]]+\\]|(?<!:):[\\w-]+(?:\\([^)]*\\))?",s))
    pseudo_elements=len(re.findall(r"::[\\w-]+",s))
    cleaned=re.sub(r"::[\\w-]+|:[\\w-]+(?:\\([^)]*\\))?|\\[[^\\]]+\\]|#[\\w-]+|\\.[\\w-]+"," ",s)
    elements=len(re.findall(r"(?:^|[\\s>+~])([a-zA-Z][\\w-]*)",cleaned))+pseudo_elements
    return (ids+extra[0],classes+extra[1],elements+extra[2])

def parse_rules(css):
    css=re.sub(r"/\\*.*?\\*/","",css,flags=re.S)
    rules=[]; pos=0
    while True:
        start=css.find("{",pos)
        if start<0: break
        end=css.find("}",start+1)
        if end<0: break
        selector=css[pos:start].strip(); body=css[start+1:end]
        pos=end+1
        if not selector or selector.startswith("@"): continue
        important=len(re.findall(r"!\\s*important\\b",body,re.I))
        for item in split_selectors(selector):
            rules.append({"selector":item,"specificity":specificity(item),"important_declarations":important})
    return rules

def analyze(css):
    rules=parse_rules(css); counts=collections.Counter(r["selector"] for r in rules)
    return {"rules":rules,"duplicate_selectors":{k:v for k,v in counts.items() if v>1},
            "important_declarations":sum(r["important_declarations"] for r in rules),
            "high_specificity":[r for r in rules if r["specificity"][0]>0 or r["specificity"][1]>3]}

def self_test():
    assert specificity("#app .card:hover")==(1,2,0)
    assert specificity(":where(#app) .card")==(0,1,0)
    result=analyze(".x { color:red } .x { color:blue !important }")
    assert result["duplicate_selectors"][".x"]==2 and result["important_declarations"]==1
    print("csscascade self-test: OK")

def main():
    p=argparse.ArgumentParser(description="Inspect CSS selector weight and cascade hotspots.")
    p.add_argument("file",nargs="?"); p.add_argument("--json",action="store_true"); p.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    if a.self_test: self_test(); return 0
    if not a.file: p.error("provide a CSS file")
    try: result=analyze(Path(a.file).read_text(encoding="utf-8"))
    except OSError as exc: print(f"csscascade: {exc}",file=sys.stderr); return 2
    if a.json: print(json.dumps(result,indent=2))
    else:
        for r in result["rules"]: print(f'{r["specificity"]!s:14} {r["selector"]}')
        print(f'\n{len(result["duplicate_selectors"])} duplicate selector(s); {result["important_declarations"]} !important declaration(s)')
    return 0
if __name__=="__main__": raise SystemExit(main())
