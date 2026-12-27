from dualloop.demo import *
from dualloop.skills import registry
if __name__=='__main__':
    orders=list(map(order,[277,815,811,3]))
    guard()
    b=Brain()
    try:
        print("warm", b(registry().prompt(orders[0].text,orders[0].width)))
        run(b,orders,False,"reverse")
        run(b,orders,True,"reverse_serial")
    finally:b.close()
