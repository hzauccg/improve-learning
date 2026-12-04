"""Shared catalog. Subject modules own lessons, practice and evidence schemas."""
SUBJECTS=(
    dict(id='math',title='数学',english='MATHEMATICS',endpoint='math_home',theme='math',description='从数与位置到严密推导。',detail='实数、平面直角坐标系、勾股定理 · 互动讲解、配套练习与中考真题实盘。'),
    dict(id='cpp',title='C++ 编程',english='COMPUTER SCIENCE',endpoint='cpp.catalog',theme='cpp',description='预测程序，动手验证，解释为什么。',detail='CCF 入门、基础、提高 · 24 章 · 在线编译与评测。'),
    dict(id='history',title='初中历史',english='HISTORY',endpoint='history.catalog',theme='history',description='沿着时间线，学会用证据理解历史。',detail='中国史与世界史六大板块 · 选择与材料题 · 中考试卷来源。'),
)
