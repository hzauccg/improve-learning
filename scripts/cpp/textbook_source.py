"""Complete introductory-book sections, including shared-page tails and appendices."""
import hashlib
import re

# Visually checked against the supplied PDF, not inferred from OCR spacing.
VISUAL_CORRECTIONS={
 '5.4': '''PDF第240–241页目视核对：练习（7）WiFi题的原书文字“输出仅1行”与跨页样例相互矛盾。样例1输出确实是两行Sorry和Success（Success在下一页），不能说是OCR多拼了下一题；样例1第二个密码原书还漏了结尾F，写NOIP@CC，而设定密码为NOIP@CCF。请完整呈现教材冲突与明确校正说明，作为观察任务，要求学生选择“每次尝试反馈”或“结束时统一反馈”并解释，不使用有歧义的唯一输出自动判分。保留两个原样例并注明修正演示时应补F，避免当作学生答错。''',
 '5.5': '''PDF第251页目视核对：练习（5）鞍点原书矩阵是11 3 5 6 9 / 12 4 7 8 10 / 10 5 6 9 11 / 8 6 4 7 2 / 15 10 11 20 25；输出4 1 8。这组确实第4行最大8同时第1列最小8。不要改成别的矩阵或not found。''',
 '5.3': '''PDF第223–227页已逐页目视核对：教材第215页练习（5）包含test(5)-1与test(5)-2两个程序，不是两道连续题号。test(5)-1输入为10，下一行99 23 56 48 23 56 58 99 14 95（10个两位整数，不能拆为20个一位数）；cout<<array[k]<<""，没有分隔空格，重复数仍输出，不能叫去重。test(5)-2输入12 17，下一行2 4 6 9 11 15 17 18 19 20 21 25。两个程序均是要求学生写输出，题面不能给最终答案。练习（6）是世博会志愿者选拔，按笔试成绩降序、同分按报名号升序；样例6 3及6条报名号/成绩。练习（7）是奖学金：语数英三科总分降序，同总分按语文降序，再同分按学号升序，6≤n≤300，输出前5名学号与总分；不能遗漏本题或与志愿者合并。练习（8）才是明明的随机数去重排序。（9）矩形分割，（10）最近元素。'''
}


def intro_sources(book, pages):
    sections=[(ch,s,i) for ch in book['chapters'] for i,s in enumerate(ch['sections'])]
    starts={}
    for ch,s,i in sections:
        if ch['number']==1:continue
        pattern=r'(?m)^\s*\*?\s*'+r'\s*\.\s*'.join(s['id'].split('.'))+r'(?![\d.])\s+[^\n]+'
        matches=list(re.finditer(pattern,pages[s['pdf_page']-1]))
        if not matches:raise ValueError('Missing textbook heading '+s['id'])
        # Repeated running headings precede the actual heading on a shared page.
        starts[s['id']]=(s['pdf_page'],matches[-1].start())
    appendix_page=64
    appendix_start=re.search(r'(?m)^\s*附录 B\s+',pages[appendix_page-1]).start()
    appendix=pages[63][appendix_start:]+'\n'+'\n'.join(pages[64:66])
    b_end=re.search(r'(?m)^附录 C\s+',appendix).start()
    for index,(ch,s,i) in enumerate(sections):
        if ch['number']==1:continue
        first,offset=starts[s['id']]
        if s['id']=='2.6':last,end=appendix_page,appendix_start
        elif index+1<len(sections):last,end=starts[sections[index+1][1]['id']]
        else:last,end=268,len(pages[267]) # printed page 260; references are not lessons
        chunks=[]
        for page in range(first,last+1):
            text=pages[page-1][offset if page==first else 0:end if page==last else None]
            if text.strip():chunks.append(f'\n[教材第{page-8}页 / PDF第{page}页]\n'+text)
        selected=list(range(first,last+1))
        text='\n'.join(chunks)
        if s['id']=='2.1':text+='\n[补充附录B：教材56–57页]\n'+appendix[:b_end];selected+=list(range(64,66))
        if s['id']=='2.2':text+='\n[补充附录C：教材57–58页]\n'+appendix[b_end:];selected+=list(range(65,67))
        if s['id'] in VISUAL_CORRECTIONS:text+='\n[原PDF目视核对的OCR校正，优先于上方字符间距]\n'+VISUAL_CORRECTIONS[s['id']]
        yield dict(id=ch['id']+'-s'+str(i+1).zfill(2),chapter=ch['id'],book='intro',number=s['id'],title=s['title'],page=s['page'],source_sha256=book['sha256'],excerpt_sha256=hashlib.sha256(text.encode()).hexdigest(),pdf_pages=sorted(set(selected)),text=text)


def example_ids(text):
    found=[]
    for match in re.finditer(r'【([^】]{1,50})】',text):
        label=re.sub(r'\s+\d+\s*[）)]','',match[1])
        label=re.sub(r'\s+','',label)
        m=re.fullmatch(r'[*★]?例(\d+\.\d+)',label)
        if m and m[1] not in found:found.append(m[1])
    return found


BASIC_VISUAL_CORRECTIONS={
 '4.1': 'PDF第95页表4.2已目视核对：指针变量p本身也占存储空间，p保存地址、&p是指针变量自身地址、*p是所指对象。原书“int *p;定义p没有空间”须澄清为没有为所指对象另外分配空间，不能说指针本身不占空间。未经初始化的局部指针不可解引用。',
 '4.6': 'PDF第116页（教材108页）练习（11）图1为p指向m、q指向n；图2为p和q都指向n，m仍独立存在。题干必须完整呈现这两种连线，可用等宽图 p→m, q→n / p→n←q；不能只说如图而无图。第115页（107页）练习（7）原书cp=x+y、dp=x-y和void main确实有误，原题保留并说明先判断能否编译、提出修正，再分析修正版；不把错误程序硬判成有确定输出。',
 '5.1': 'PDF第117–118页图5.1和图5.2已目视核对：121在指定单字节编码示例中为01111001，文本字符1、2、1分别为00110001、00110010、00110001；这不代表任意C++ int只有1字节。图5.2数据流为磁盘→输入文件缓冲区→程序数据、程序数据→输出文件缓冲区→磁盘；文件过程为定义文件类型变量/建立缓冲区→打开→读写→关闭/清理缓冲区。讲解要用具体数据逐步演示这两条路径。书中比赛文件规定是该版教材背景；本站输入框使用标准输入，文件示例在临时目录准备文件，不能要求读取学生真实磁盘文件。',
}

def basic_sources(book, pages):
    """Exact heading boundaries preserve shared-page tails and chapter exercises."""
    sections=[(ch,s,i) for ch in book['chapters'] for i,s in enumerate(ch['sections'])]
    starts={}
    for ch,s,i in sections:
        pattern=r'(?m)^\s*\*?\s*'+r'\s*\.\s*'.join(s['id'].split('.'))+r'(?![\d.])\s+[^\n]+'
        matches=list(re.finditer(pattern,pages[s['pdf_page']-1]))
        if not matches:raise ValueError('Missing textbook heading '+s['id'])
        starts[s['id']]=(s['pdf_page'],0 if i==0 else matches[-1].start())
    for index,(ch,s,i) in enumerate(sections):
        first,offset=starts[s['id']]
        if index+1<len(sections):last,end=starts[sections[index+1][1]['id']]
        else:
            last=253
            end=re.search(r'索\s+引',pages[last-1]).start()
        chunks=[];selected=[]
        for page in range(first,last+1):
            text=pages[page-1][offset if page==first else 0:end if page==last else None]
            if text.strip():chunks.append(f'\n[教材第{page-8}页 / PDF第{page}页]\n'+text);selected.append(page)
        text='\n'.join(chunks)
        if s['id'] in BASIC_VISUAL_CORRECTIONS:text+='\n[原PDF目视核对与教学澄清]\n'+BASIC_VISUAL_CORRECTIONS[s['id']]
        yield dict(id=ch['id']+'-s'+str(i+1).zfill(2),chapter=ch['id'],book='basic',number=s['id'],title=s['title'],page=s['page'],source_sha256=book['sha256'],excerpt_sha256=hashlib.sha256(text.encode()).hexdigest(),pdf_pages=selected,text=text)
