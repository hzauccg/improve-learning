"""Trusted subprocess bootstrap; no application modules, database or credentials loaded."""
import os
import resource
import sys
cpu=int(sys.argv[1])
for kind,value in [(resource.RLIMIT_CPU,cpu),(resource.RLIMIT_FSIZE,16*1024*1024),(resource.RLIMIT_NOFILE,64),(resource.RLIMIT_CORE,0)]:
    resource.setrlimit(kind,(value,value+1 if kind==resource.RLIMIT_CPU else value))
os.execv(sys.argv[2],sys.argv[2:])
