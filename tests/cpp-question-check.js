// Run from the repository root with macOS JavaScriptCore's jsc.
var window={};
load('mathsite/static/cpp-question.js');
function equal(actual,expected,label){if(actual!==expected)throw Error(label+'\n'+actual);}
var format=window.CppQuestion.formatCode;
var misleading='int x=0, y=0, z=0;\nif (x>0)\n    y=1;\n    z=2;';
equal(format(misleading),misleading,'Existing indentation is part of the question');
equal(format('int a=4; a=a+3; a*=2;'),'int a=4;\na=a+3;\na*=2;','Separate statements');
equal(format('for(int i=0;i<3;i++){cout << ";{}"; cout << i;}'),'for(int i=0;i<3;i++){\n    cout << ";{}";\n    cout << i;\n}','Preserve for headers and punctuation inside strings');
for(var source of ['cout << "\\n";','char c=\';\';','int x=1; // keep the rest commented out','cout << R"(a;{b})";','#define TWICE(x) x; x;'])equal(format(source),source,'Preserve escapes, literals and comments');
print('PASS code-formatting preservation checks');
