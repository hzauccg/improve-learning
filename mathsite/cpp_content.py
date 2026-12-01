"""Versioned CCF chapter index and original, chapter-aligned online exercises."""
import json
from pathlib import Path
BOOKS=json.loads((Path(__file__).parent/'data/cpp-books.json').read_text())
CHAPTERS={c['id']:dict(c,book_name=b['name'],book_title=b['title'],offset=b['offset']) for b in BOOKS for c in b['chapters']}
VERSION='cpp-2026-11-v1'
STARTER='#include <iostream>\n#include <vector>\n#include <string>\n#include <algorithm>\nusing namespace std;\n\nint main() {\n    // 先读入，再处理，最后输出\n    \n    return 0;\n}\n'
# Samples are public. Remaining tests are held on the server; output comparison ignores whitespace only.
SPECS=[
('intro-01','分装与余数','把 n 颗糖每 k 颗装一袋，输出装满的袋数和剩余颗数。','两个整数 n k；0≤n≤1000000，1≤k≤1000。','两个整数，用空格分隔。',[('17 5','3 2','普通分装'),('0 3','0 0','零数量'),('12 4','3 0','恰好整除'),('2 8','0 2','不足一袋')]),
('intro-02','交换后计算','读入 a、b，先交换二者，再输出新的 a、b 和 a-b。','两个整数，-1000000≤a,b≤1000000。','三个整数。',[('3 8','8 3 5','基本交换'),('-5 2','2 -5 7','负数'),('7 7','7 7 0','相同数'),('0 -3','-3 0 -3','零与负数')]),
('intro-03','三角形分类','给出三条长度。若不能组成三角形输出 INVALID；否则按直角、锐角、钝角分别输出 RIGHT、ACUTE、OBTUSE。','三个正整数，均不超过 10000，输入不保证顺序。','一个大写单词。',[('3 4 5','RIGHT','直角'),('5 2 2','INVALID','不满足三角形条件'),('3 3 3','ACUTE','锐角'),('4 2 3','OBTUSE','钝角且乱序'),('2 3 5','INVALID','退化边界')]),
('intro-04','累计奇数','求 1 到 n（含 n）中所有奇数的和。建议先用循环实现，再思考规律。','一个整数 0≤n≤100000。','一个整数；结果可能超出较小整数类型的范围。',[('7','16','奇数上界'),('0','0','空范围'),('8','16','偶数上界'),('100000','2500000000','大结果')]),
('intro-05','最大值与第一次出现','读入一组整数，输出最大值及其第一次出现的下标（从 0 开始）。','第一行 n，1≤n≤1000；第二行 n 个 [-100000,100000] 内整数。','最大值和下标。',[('5\n2 9 3 9 1','9 1','重复最大值'),('1\n-7','-7 0','单个负数'),('3\n-8 -2 -5','-2 1','全负数'),('4\n0 0 0 0','0 0','全部相同')]),
('basic-01','数根函数','把非负整数各位相加，反复执行，直到只剩一位。请把一次数位求和写成函数。','一行十进制整数，最多 1000 位，可有前导零。','一位数字。',[('39','3','多轮求和'),('0','0','零'),('00018','9','前导零'),('9'*1000,'9','超出整数范围')]),
('basic-02','提取数字字符','统计输入一整行中数字字符 0–9 的个数。空格也是输入的一部分。','一行长度 0–1000 的 ASCII 文本。','一个整数。',[('Room 7 floor 12','3','含空格'),('','0','空行'),('abc!?','0','没有数字'),('0 1 2 3 4 5 6 7 8 9','10','所有数字')]),
('basic-03','学生名单排序','按分数从高到低排序，分数相同则按姓名字典序从小到大。每条记录的姓名与分数必须保持对应。','n（1–100），随后 n 行：英文字母姓名和整数分数（0–100）。姓名不重复。','每行输出姓名和分数。',[('3\nBo 90\nAmy 90\nCat 70','Amy 90\nBo 90\nCat 70','同分次关键字'),('1\nZ 0','Z 0','单记录'),('3\nc 1\na 3\nb 2','a 3\nb 2\nc 1','逆序分数')]),
('basic-04','原地反转','读入数组并原地反转，然后输出。请尝试用首尾指针（或下标）向中间移动；评测验证输出，具体指针用法由自己或助手复核。','n（1–1000），随后 n 个 [-10000,10000] 整数。','反转后的数组。',[('5\n1 2 3 4 5','5 4 3 2 1','奇数长度'),('1\n8','8','单元素'),('4\n-1 0 2 2','2 2 0 -1','偶数与重复')]),
('basic-05','读到输入结束','持续读取整数直到输入结束，输出和。它与文件流逐项读取使用同样的成功判断；本站使用标准输入。','0–1000 个整数，每个在 [-1000000,1000000]；可能分布在多行。','一个整数。',[('1 2\n3','6','多行'),('','0','空输入'),('-5 5 8','8','正负抵消'),('7','7','最后一项')]),
('basic-06','括号检查器','判断只由 ()[]{} 组成的字符串是否正确嵌套。合法输出 YES，否则 NO。空串合法。','一行 0–1000 个括号字符。','YES 或 NO。',[('([]{})','YES','混合嵌套'),('([)]','NO','类型错配'),(')(','NO','非法前缀'),('((','NO','残留左括号'),('','YES','空串')]),
('basic-07','硬币组合枚举','用面值 1、2、5 的硬币组成 n 元，每种无限多。求不同数量组合的个数，排列顺序不算不同。','一个整数 0≤n≤1000。','一个整数。',[('5','4','基本组合'),('0','1','空组合'),('1','1','最小正数'),('10','10','避免排列重复')]),
('basic-08','最大公约数','求两个非负整数的最大公约数。约定 gcd(0,0)=0。','a b，0≤a,b≤1000000000。','一个整数。',[('18 12','6','普通余数'),('0 7','7','一个零'),('0 0','0','两个零'),('17 13','1','互质'),('1000000000 500000000','500000000','整除')]),
('basic-09','排序与去重','把整数从小到大输出，每个不同的整数只输出一次。','n（0–1000），随后 n 个 [-1000000,1000000] 整数。','一行互不相同且递增的整数；n=0 时输出空行。',[('6\n3 1 3 2 1 -1','-1 1 2 3','乱序与重复'),('0','', '空序列'),('4\n7 7 7 7','7','全部重复')]),
('advanced-01','子树大小','给定一棵以 1 为根的无向树，按编号输出每个节点子树的节点数（含自身）。','n（1–1000），随后 n-1 条边 u v，保证为树。','n 个整数。',[('5\n1 2\n1 3\n3 4\n3 5','5 1 3 1 1','分叉树'),('1','1','单节点'),('4\n1 2\n2 3\n3 4','4 3 2 1','链形')]),
('advanced-02','最小堆操作','维护一个初始为空的最小堆。push x 插入；pop 删除并输出最小值，空堆输出 EMPTY。','q（1–1000），随后 q 行操作。x 为 [-1000000,1000000] 整数。','每个 pop 对应一行。',[('5\npush 5\npush 2\npop\npop\npop','2\n5\nEMPTY','删除与空堆'),('4\npush -1\npush -1\npop\npop','-1\n-1','负数重复'),('1\npop','EMPTY','初始空堆')]),
('advanced-03','连接之后还剩几组','n 个点最初互不连接。依次加入 m 条无向边，最后输出连通分量个数。允许自环和重复边。','n m（1≤n≤1000，0≤m≤2000），随后 m 行端点，编号 1–n。','一个整数。',[('5 3\n1 2\n2 3\n4 5','2','多个分量'),('4 0','4','没有边'),('3 4\n1 1\n1 2\n2 1\n2 2','2','重复边和自环')]),
('advanced-04','无权图最短路','求无向图中从节点 1 到节点 n 的最少边数，不可达输出 -1。','n m（1≤n≤1000，0≤m≤2000），随后 m 条边；可有重复边和自环。','一个整数。',[('4 4\n1 2\n2 4\n1 3\n3 4','2','两条同长路径'),('1 0','0','起终点相同'),('3 1\n1 2','-1','不可达'),('4 4\n1 2\n2 3\n3 1\n3 4','2','环')]),
('advanced-05','检查二分图','判断整个无向图能否二染色，使每条边两端颜色不同。能则 YES，否则 NO。','n m（1≤n≤1000，0≤m≤2000），随后 m 条边。','YES 或 NO。',[('4 4\n1 2\n2 3\n3 4\n4 1','YES','偶环'),('3 3\n1 2\n2 3\n3 1','NO','奇环'),('5 3\n3 4\n4 5\n5 3','NO','其他分量中的奇环'),('1 1\n1 1','NO','自环'),('4 0','YES','孤立点')]),
('advanced-06','不同整数有多少','统计输入整数中不同值的个数，建议用存储完整键的哈希集合。不能把哈希值相同直接当成整数相同。','n（0–10000），随后 n 个 [-1000000000,1000000000] 整数。','一个整数。',[('5\n1 2 1 3 2','3','重复值'),('0','0','空集合'),('4\n-1 0 1000 -1','3','负数'),('4\n1 1001 2001 3001','4','同余不等于相同')]),
('advanced-07','归并排序练习','将数组升序输出。尝试自己实现归并排序；自动评测验证输出，不把调用 sort 判作已掌握归并原理。','n（0–1000），随后 n 个 [-1000000,1000000] 整数。','排序后的所有元素，保留重复值。',[('5\n5 1 3 1 -2','-2 1 1 3 5','重复值'),('0','','空数组'),('1\n7','7','单元素'),('5\n5 4 3 2 1','1 2 3 4 5','逆序')]),
('advanced-08','安排最多活动','每个活动为半开区间 [s,e)，s<e。一次只能参加一个，端点接触兼容。求最多能参加多少个。','n（0–1000），随后 n 行 s e，0≤s<e≤1000000。','一个整数。',[('4\n1 3\n2 5\n3 4\n4 6','3','端点接触'),('0','0','没有活动'),('3\n0 100\n1 2\n2 3','2','长区间反例'),('3\n1 4\n2 4\n3 4','1','相同结束时间')]),
('advanced-09','0/1 背包','每件物品最多选一次，总重量不超过容量 W，求最大总价值。允许不装满。','n W（0≤n≤100，0≤W≤1000），随后 n 行 w v，1≤w≤1000，0≤v≤10000。','一个整数。',[('3 5\n2 3\n3 4\n4 5','7','组合优于单件'),('1 4\n2 3','3','不能重复使用'),('1 0\n1 5','0','零容量'),('0 10','0','没有物品'),('2 2\n3 10\n1 1','1','超重与未装满')]),
('advanced-10','快速幂取模','计算 a 的 n 次方对 m 取余。n=0 时按空乘积 1 计算。','a n m；0≤a≤1000000000，0≤n≤1000000000000000000，1≤m≤1000000000。','一个整数。',[('2 10 1000','24','普通幂'),('3 0 7','1','零指数'),('7 0 1','0','模 1'),('1000000000 2 999999937',str(pow(1000000000,2,999999937)),'中间乘法范围'),('2 1000000000000000000 1000000000',str(pow(2,10**18,10**9)),'大指数')]),
]
TASKS={row[0]:dict(id=row[0],version=VERSION,title=row[1],prompt=row[2],input=row[3],output=row[4],starter=STARTER,origin='本站原创配套题 · 对标本章核心概念',cases=[dict(input=i,output=o,label=l) for i,o,l in row[5]]) for row in SPECS}
TEXTBOOK=json.loads((Path(__file__).parent/'data/cpp-textbook-intro01.json').read_text())
_intro_path=Path(__file__).parent/'data/cpp-textbook-intro.json'
TEXTBOOK_CHAPTERS=json.loads(_intro_path.read_text())['chapters'] if _intro_path.exists() else [TEXTBOOK]
# Each published book brings its own audited exercises into the same learning flow.
for _book in BOOKS:
    if _book['id']=='intro':continue
    _path=Path(__file__).parent/'data'/('cpp-textbook-'+_book['id']+'.json')
    if _path.exists():TEXTBOOK_CHAPTERS+=json.loads(_path.read_text())['chapters']
TEXTBOOKS={chapter['chapter']:chapter for chapter in TEXTBOOK_CHAPTERS}
TEXTBOOK_TASKS={t['id']:t for chapter in TEXTBOOK_CHAPTERS for t in chapter['exercises']}
ALL_TASKS={**TASKS,**TEXTBOOK_TASKS}

def textbook_tasks(chapter=None,section=None):
    return [public_task(t) for t in TEXTBOOK_TASKS.values() if (chapter is None or t['chapter']==chapter) and (section is None or t['section']==section)]

def public_task(task):
    return {**{k:v for k,v in task.items() if k not in ('cases','reference_code')},'numeric':any(c.get('numeric') for c in task['cases']),'sample':None if task.get('hide_sample') or not task['cases'] else task['cases'][0]}

def skill_catalog():
    from .cpp_lessons import COURSE
    rules={k['id']:(k['title'],c['chapter'],k['explanation']) for c in TEXTBOOK_CHAPTERS for k in c.get('knowledge',[])}
    return {**{'cpp:'+c['id']:(c['title'],c['id'],c['advice']) for c in CHAPTERS.values()},**{'cpp:'+s['id']:(s['title'],s['id'],s['takeaway']) for s in COURSE['sections'].values()},**rules}
