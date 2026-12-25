from coarse import execute
text='\u8ba9\u84dd\u5757\u843d\u5728\u7ea2\u5757\u9876\u4e0a\u3002'
for label,layout in [('swap',(2,0,1,None)),('shift',(None,2,1,0))]:
    execute(label,layout,text,False)
