# 中国象棋人机对弈系统
基于Python开发的控制台象棋人机博弈程序
## 技术栈
Python3 | 子进程 | UCI协议 | Ollama（DeepSeek-R1）
## 功能
1. 调用Pikafish皮卡鱼象棋引擎实现AI自动走棋
2. 棋盘坐标转换、FEN棋局序列化
3. 本地大模型对每一步招法进行战术点评
## 运行说明
1. 自行下载Pikafish象棋引擎放入项目目录
2. 本地启动Ollama并拉取deepseek-r1模型
3. 执行python main.py启动程序
