from top_check import *
for n in [3,284,277]:
    for mode in (['adaptive'] if n==3 else ['original','priority','adaptive']):
        test(n,mode,n==3)
        time.sleep(1)
