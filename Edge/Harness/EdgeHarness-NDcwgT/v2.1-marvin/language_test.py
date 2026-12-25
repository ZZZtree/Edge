from planner import Brain
from adaptive import CASES

b = Brain()
try:
    b.start()
    for _, _, _, text, h, t in CASES:
        print(text, b.plan(text), flush=True)
    for text in [
        "双手举起红块40厘米停1秒",
        "帮我抓一条鱼",
        "张开左手",
        "双手托起红块，抬高六点五厘米，等1.75秒再放下",
    ]:
        try:
            print(text, b.plan(text), flush=True)
        except ValueError as e:
            print(text, str(e))
finally:
    b.stop()
