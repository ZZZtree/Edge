from dualloop.brain import Brain
b=Brain()
try:
 print(b(dict(system='你是桌游机器人，只输出选择的杯位编号或问号。',text='球放在2号位杯下，3个杯子交换位置。现在从左到右依次是原来3、1、2号位的杯子，应该拿起现在几号位的杯子？',grammar='root ::= [123?]')))
finally:b.close()
