from pathlib import Path
import time,json
from .brain import Brain
ROOT=Path(__file__).resolve().parent
SYS="""你是桌面双臂规划器。按机器人自身左右分配，同侧手抓同侧物体。只输出动作编码。左罐表示左手提绿罐，右盒表示右手提蓝盒，以此类推。并表示同时，后表示前一项完成再执行后一项。双抬表示两手同时抬同一根杆，左稳后右扶表示左手先抓稳杆再由右手协助，左交右表示左手交杆给右手。左开后右存后左关表示左手拉抽屉右手收罐左手关屉。缺少目标、冲突、跨侧、未知动作均输出停。"""
GRAM='''root ::= "停" | pick | pick [并后] pick | "双抬" | "左稳后右扶" | "左交右" | "左开后右存后左关"
pick ::= [左右] [罐盒]'''
def ask(b,obs,cmd,free=False,geometry=False):
    t=time.monotonic()
    grammar=GRAM
    if obs.startswith(('左绿罐','左蓝盒')):
        l,r=('左罐','右盒') if obs.startswith('左绿罐') else ('左盒','右罐')
        grammar=f'root ::= "停" | "{l}" | "{r}" | "{l}" [并后] "{r}" | "{r}" [并后] "{l}"'
        if not free:obs+=f'。当前可用动作 {l} 和 {r}'
    system=SYS
    if free:
        grammar=GRAM
        system="你负责根据实时观测分配机械臂。每个动作第一个字为目标所在的方位（左或右），第二个字为目标类别（罐或盒）。左右位置每轮都会变化，必须从本轮观测中读取。两项并行用并连接，两项顺序执行用后连接。缺少目标或禁止动作输出停。"
        obs="绿罐位于机器人"+('左' if obs.startswith('左绿罐') else '右')+"侧，蓝盒位于机器人"+('右' if obs.startswith('左绿罐') else '左')+"侧"
    if cmd.startswith('只抓'):cmd='抓起'+cmd[2:]
    if geometry:
        obs=obs.replace('绿罐','圆头棒').replace('蓝盒','长块')
        system=system.replace('绿罐','圆头棒').replace('蓝盒','长块')+"。动作编码罐代表圆头棒，盒代表平顶长块。"
    a=b(dict(system=system+("。同时、一起、两件都提起用并；先再用后。" if geometry else "。同时、一起、分别提起两件物品用并；先再用后。罐子即绿罐，盒子即蓝盒。"),text="当前观测："+obs+"。用户要求："+cmd,grammar=grammar))
    return a.strip(),round(time.monotonic()-t,3)
if __name__=="__main__":
    b=Brain()
    try:
        for obs,txt in [('左绿罐右蓝盒','把蓝盒和绿罐同时提起'),('左蓝盒右绿罐','先抓罐子再抓盒子'),('左蓝盒右绿罐','提起蓝盒'),('双把手杆','两只手一起把杆抬高'),('双把手杆','把杆从左手传给右手'),('左抽屉右绿罐','把绿罐收入抽屉再关上'),('左蓝盒右绿罐','提起红球')]:
            print(obs,txt,ask(b,obs,txt),flush=True)
    finally:b.close()
