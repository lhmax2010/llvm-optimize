"""Define the published QB build scope and validate a complete Chromium run."""
import re

LINKS=("libchromium-impl.so","libchromium-ewk.so","chrome_tizen")
# The x86_64 QB 1260642 Ninja invocation, with the duplicate target removed.
TARGETS=("wrt","wrt-service","wrt-service-launcher","ewk-interface","chrome_tizen",
         "efl_webprocess","chromium-ewk","efl_webview_app","mini_browser","ubrowser",*LINKS[:2])
QB_STEPS=40977
METRICS=dict(zip(LINKS,("main_library_ms","ewk_link_ms","browser_link_ms")))


def validate_steps(steps):
    if steps<10000 or 100*abs(steps-QB_STEPS)>2*QB_STEPS:
        raise ValueError(f"Chromium COMPILE_O steps={steps}; QB 1260642 x86_64={QB_STEPS}; tolerance=2%")


def dry_steps(text):
    return sum(bool(re.match(r"^\[\d+/\d+\].*\b(?:CC|CXX|OBJC|OBJCXX)\s+.*\.o\s*$",line))
               for line in text.splitlines())


def validate_result(timing,out):
    row=re.search(r"(?m)^TYPE COMPILE_O (.*)$",timing)
    result={key:int(value) for key,value in re.findall(r"(\w+)=(\d+)",row[1])} if row else {}
    validate_steps(result.get("steps",0))
    entries={}
    with (out/".ninja_log").open() as log:
        for line in log:
            fields=line.rstrip("\n").split("\t")
            if len(fields)>=5 and re.fullmatch(r"[0-9]+",fields[0]) and fields[1].isdecimal():
                name=fields[3].removeprefix("./")
                if name in LINKS:
                    entries[name]=int(fields[1])-int(fields[0])
    for name in LINKS:
        linked=out/name
        if name not in entries or not linked.is_file() or linked.stat().st_size==0:
            raise ValueError(f"REQUIRED_LINK_MISSING {name}: must be built and present")
        result[METRICS[name]]=entries[name]
    return result
