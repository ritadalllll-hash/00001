#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
百度搜索爬虫程序

功能：
- 爬取百度搜索结果
- 支持动态参数搜索
- 提取标题、概要、URL和封面图片URL
- 返回普通文本数据

使用方法：
1. 创建虚拟环境：python -m venv venv
2. 激活虚拟环境：
   - Windows: venv\Scripts\activate
   - Linux/Mac: source venv/bin/activate
3. 安装依赖：pip install requests beautifulsoup4 lxml
4. 运行程序：python baidu_search_spider.py <搜索关键词>
"""

import sys
import requests
from bs4 import BeautifulSoup
import time
import random


def baidu_search(keyword):
    """
    爬取百度搜索结果
    
    参数：
        keyword: 搜索关键词
        
    返回：
        搜索结果列表，每个结果包含标题、概要、URL和封面图片URL
    """
    # 构建搜索URL
    base_url = 'https://www.baidu.com/s'
    params = {
        'ie': 'utf-8',
        'f': '3',
        'rsv_bp': '1',
        'rsv_idx': '1',
        'tn': 'baidu',
        'wd': keyword
    }
    
    # 创建会话对象，用于保存cookies
    session = requests.Session()
    
    # 设置请求头
    headers = {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'accept-encoding': 'gzip, deflate, br, zstd',
        'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'cache-control': 'max-age=0',
        'connection': 'keep-alive',
        'host': 'www.baidu.com',
        'sec-ch-ua': '"Chromium";v="142", "Microsoft Edge";v="142", "Not_A Brand";v="99"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'document',
        'sec-fetch-mode': 'navigate',
        'sec-fetch-site': 'same-origin',
        'sec-fetch-user': '?1',
        'upgrade-insecure-requests': '1',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0'
    }
    
    # 设置会话的请求头
    session.headers.update(headers)
    
    try:
        # 随机延时，避免请求过于频繁
        time.sleep(random.uniform(2, 5))
        
        # 发送请求
        print(f"正在搜索: {keyword}")
        print(f"请求URL: {base_url}")
        print(f"请求参数: {params}")
        
        # 先访问百度首页，获取cookies
        print("正在访问百度首页，获取cookies...")
        session.get('https://www.baidu.com/', timeout=10)
        
        # 发送搜索请求
        response = session.get(base_url, params=params, timeout=10)
        response.raise_for_status()  # 检查请求是否成功
        
        # 检查响应头
        print(f"响应状态码: {response.status_code}")
        print(f"响应编码: {response.encoding}")
        print(f"内容长度: {len(response.content)} 字节")
        print(f"响应头: {dict(response.headers)}")
        
        # 处理压缩内容
        import gzip
        import zlib
        import brotli
        
        content = response.content
        content_encoding = response.headers.get('Content-Encoding')
        
        if content_encoding:
            print(f"检测到内容编码: {content_encoding}")
            try:
                if 'gzip' in content_encoding:
                    content = gzip.decompress(content)
                    print("已解压缩gzip内容")
                elif 'deflate' in content_encoding:
                    content = zlib.decompress(content)
                    print("已解压缩deflate内容")
                elif 'br' in content_encoding:
                    content = brotli.decompress(content)
                    print("已解压缩brotli内容")
            except Exception as e:
                print(f"解压缩失败: {e}")
        
        # 尝试多种编码方式
        encodings_to_try = ['utf-8', 'gbk', 'gb2312', 'iso-8859-1']
        html_content = None
        
        for encoding in encodings_to_try:
            try:
                html_content = content.decode(encoding)
                print(f"成功使用 {encoding} 解码内容")
                break
            except UnicodeDecodeError:
                print(f"使用 {encoding} 解码失败")
                continue
        
        if not html_content:
            # 如果所有编码都失败，使用默认编码
            html_content = response.text
            print("使用默认编码解码")
            
        # 检查页面标题
        if '<title>' in html_content and '</title>' in html_content:
            title_start = html_content.find('<title>') + 7
            title_end = html_content.find('</title>')
            print(f"页面标题: {html_content[title_start:title_end]}")
        
        # 调试：保存页面内容到文件
        with open('baidu_page.html', 'wb') as f:
            f.write(response.content)
        print("原始页面内容已保存到 baidu_page.html 用于调试")
        
        # 保存解码后的内容到另一个文件
        with open('baidu_decoded.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
        print("解码后的页面内容已保存到 baidu_decoded.html 用于调试")
        
        # 检查响应是否包含安全验证
        if '百度安全验证' in html_content:
            print("检测到百度安全验证页面，可能被反爬机制拦截")
            # 尝试刷新页面获取验证
            print("尝试再次访问...")
            time.sleep(random.uniform(3, 6))
            response = session.get(base_url, params=params, timeout=10)
            response.raise_for_status()
            html_content = response.text
            
            if '百度安全验证' in html_content:
                print("仍然被安全验证拦截，无法获取搜索结果")
                return []
        
        # 解析HTML
        print("正在解析搜索结果...")
        soup = BeautifulSoup(html_content, 'lxml')
        
        # 提取搜索结果
        results = []
        
        # 查找搜索结果项（使用更通用的选择器策略）
        print("尝试查找搜索结果项...")
        
        # 查找所有包含h3标题的div
        h3_tags = soup.select('h3')
        print(f"找到 {len(h3_tags)} 个h3标签")
        
        # 从h3标签向上查找父容器
        result_items = []
        for h3 in h3_tags:
            # 查找包含h3标签的父容器
            parent = h3.find_parent(['div', 'li'])
            if parent and parent not in result_items:
                # 确保容器包含链接
                if parent.select_one('a'):
                    result_items.append(parent)
        
        # 如果结果不够，尝试其他选择器
        if len(result_items) < 5:
            # 尝试查找所有包含链接的div
            div_with_links = soup.select('div:has(a)')
            for div in div_with_links:
                if div not in result_items:
                    # 确保div有一定内容长度
                    if len(div.text.strip()) > 50:
                        result_items.append(div)
        
        # 去重结果
        result_items = list(dict.fromkeys(result_items))
        print(f"总共找到 {len(result_items)} 个可能的结果项")
        
        # 如果找到结果项
        if result_items:
            for i, item in enumerate(result_items, 1):
                try:
                    # 提取标题
                    title_tag = item.select_one('h3')
                    if not title_tag:
                        title_tag = item.select_one('a')
                    title = title_tag.text.strip() if title_tag else '无标题'
                    
                    # 提取URL
                    url_tag = item.select_one('a')
                    if url_tag:
                        url = url_tag.get('href', '')
                    else:
                        url = ''
                    
                    # 提取摘要
                    abstract = '无摘要'
                    
                    # 尝试从当前项中提取所有文本内容，排除标题
                    all_text = item.text.strip()
                    if title in all_text:
                        abstract = all_text.replace(title, '').strip()[:200]  # 截取前200字符
                    
                    # 如果没有提取到摘要，尝试查找p标签或span标签
                    if abstract == '无摘要' or len(abstract) < 10:
                        text_tags = item.select('p, span, div:not(h3)')
                        for tag in text_tags:
                            tag_text = tag.text.strip()
                            if tag_text and tag_text != title and len(tag_text) > 20:
                                abstract = tag_text[:200]
                                break
                    
                    # 提取封面URL
                    image_url = '无封面图片'
                    
                    # 查找所有图片标签
                    img_tags = item.select('img')
                    for img in img_tags:
                        # 尝试不同的图片属性
                        img_attributes = ['src', 'data-src', 'data-original', 'data-imgurl', 'data-loadsrc']
                        for attr in img_attributes:
                            src = img.get(attr, '')
                            if src and not src.startswith('data:'):  # 排除base64图片
                                if src.startswith('//'):
                                    image_url = 'https:' + src
                                else:
                                    image_url = src
                                break
                        if image_url != '无封面图片':
                            break
                    
                    # 添加到结果列表
                    results.append({
                        'index': i,
                        'title': title,
                        'abstract': abstract,
                        'url': url,
                        'image_url': image_url
                    })
                    
                    # 如果已经获取到5个结果，就停止（可以根据需要调整）
                    if i >= 5:
                        break
                    
                except Exception as e:
                    print(f"处理第{i}个结果时出错: {e}")
                    continue
        else:
            print("未找到搜索结果项")
        
        return results
        
    except requests.RequestException as e:
        print(f"请求出错: {e}")
        return []
    except Exception as e:
        print(f"解析出错: {e}")
        return []


def format_results(results, keyword):
    """
    格式化搜索结果为普通文本
    
    参数：
        results: 搜索结果列表
        keyword: 搜索关键词
        
    返回：
        格式化后的文本
    """
    if not results:
        return f"未找到关于 '{keyword}' 的搜索结果"
    
    formatted_text = f"🔍 搜索结果：{keyword}\n\n"
    
    for result in results:
        formatted_text += f"{result['index']}. {result['title']}\n"
        formatted_text += f"   摘要：{result['abstract']}\n"
        formatted_text += f"   URL：{result['url']}\n"
        if result['image_url'] != '无封面图片':
            formatted_text += f"   封面图：{result['image_url']}\n"
        formatted_text += "\n"
    
    return formatted_text


def main(keyword):
    """
    主函数，用于调用百度搜索爬虫并返回结果
    
    参数：
        keyword: 搜索关键词
        
    返回：
        搜索结果列表
    """
    return baidu_search(keyword)


if __name__ == "__main__":
    # 检查命令行参数
    if len(sys.argv) < 2:
        print("使用方法: python baidu_search_spider.py <搜索关键词>")
        print("示例: python baidu_search_spider.py 成都")
        sys.exit(1)
    
    # 获取搜索关键词
    keyword = ' '.join(sys.argv[1:])
    
    # 执行搜索
    search_results = main(keyword)
    
    # 格式化并输出结果
    formatted_results = format_results(search_results, keyword)
    print(formatted_results)

    # 将结果保存到文件
    with open(f"搜索结果_{keyword}.txt", "w", encoding="utf-8") as f:
        f.write(formatted_results)
    
    print(f"搜索结果已保存到: 搜索结果_{keyword}.txt")
