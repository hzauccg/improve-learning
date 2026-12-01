"""Opt-in real compiler and security checks: CPP_RUNNER_TEST=1 python -m pytest ..."""
import json
import os
from pathlib import Path
import pytest
from mathsite.cpp_runner import evaluate,available
from mathsite.cpp_content import TASKS
pytestmark=pytest.mark.skipif(os.environ.get('CPP_RUNNER_TEST')!='1' or not available(),reason='requires macOS compiler sandbox; opt in with CPP_RUNNER_TEST=1')
SOLUTIONS=json.loads((Path(__file__).parent/'fixtures/cpp-solutions.json').read_text())
@pytest.mark.parametrize('id',list(TASKS))
def test_reference_solutions(id):
    result=evaluate(SOLUTIONS[id],cases=TASKS[id]['cases'])
    assert result['status']=='passed',(id,result)

def test_diagnostics_wrong_answer_and_limits():
    r=evaluate('int main(){ bad }');assert r['status']=='compile_error' and r['diagnostics'][0]['line']==1
    r=evaluate('#include <iostream>\nint main(){std::cout<<0;}',cases=TASKS['intro-01']['cases']);assert r['status']=='failed'
    assert evaluate('int main(){while(true){}}')['status'] =='timeout'
    assert evaluate('#include <iostream>\nint main(){while(true)std::cout<<"many many characters\\n";}')['status']=='output_limit'
    assert evaluate('int main(){return 7;}')['status']=='runtime_error'

def test_sandbox_blocks_private_files_network_fork_and_profile_mutation(tmp_path):
    secret=tmp_path/'private.txt';secret.write_text('PRIVATE_MARKER_NOT_A_REAL_SECRET')
    # Preprocessor file reads are sandboxed too; a compiler cannot embed private host files.
    r=evaluate('#include "'+str(secret)+'"\nint main(){}')
    assert r['status']=='compile_error' and 'PRIVATE_MARKER' not in json.dumps(r)
    code='''#include <iostream>
#include <fstream>
#include <unistd.h>
#include <sys/socket.h>
#include <arpa/inet.h>
#include <cerrno>
int main(){
std::ifstream f("SECRET_PATH"); std::cout<<bool(f)<<" ";
std::ofstream out("OUT_PATH");std::cout<<bool(out)<<" ";
std::ofstream policy("../run.sb");std::cout<<bool(policy)<<" ";
pid_t p=fork();std::cout<<(p>=0)<<" ";if(p==0)return 0;
int s=socket(AF_INET,SOCK_STREAM,0);sockaddr_in a{};a.sin_family=AF_INET;a.sin_port=htons(8088);inet_pton(AF_INET,"127.0.0.1",&a.sin_addr);
int result=connect(s,(sockaddr*)&a,sizeof(a));std::cout<<(result<0 && (errno==EPERM || errno==EACCES || (s<0 && errno==EBADF)))<<" ";
std::ofstream local("local.txt");std::cout<<bool(local);
}'''.replace('SECRET_PATH',str(secret)).replace('OUT_PATH',str(tmp_path/'escaped.txt'))
    r=evaluate(code);assert r['status']=='ok',r
    assert r['stdout'].split()==['0','0','0','0','1','1'],r
    assert not (tmp_path/'escaped.txt').exists()


def test_reference_file_example_uses_real_files_not_empty_stdout():
    result=evaluate('#include <fstream>\nstd::ifstream input("ab.in");\nstd::ofstream output("ab.out");\nint main(){int a=0,b=0;input>>a>>b;output<<a+b;}',input_files={'ab.in':'10 5\n'},capture_files=True)
    assert result['status']=='ok' and result['stdout']==''
    assert result['files']=={'ab.in':'10 5\n','ab.out':'15'}
