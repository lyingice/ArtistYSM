"""仅下载核验过的 BSAM 插件；加载交给 Blockbench 插件管理器。"""
import gzip
import hashlib
import sys
from pathlib import Path
from http.client import HTTPException
from urllib.request import Request, urlopen

REV = '4b82909c8782cace151b1719c683c91d65c1bfc6'
SHA256 = 'c2dd2ca737e0f77fe8e1adad50240d03680584fce9a96aea11126bc3ba310eef'
URLS = [f'https://raw.githubusercontent.com/lyingice/BlockbenchSuperAgentMCP/{REV}/dist/ysm_modeling.js',
        f'https://api.github.com/repos/lyingice/BlockbenchSuperAgentMCP/contents/dist/ysm_modeling.js?ref={REV}']


def obtain(target):
    if target.exists():
        if hashlib.sha256(target.read_bytes()).hexdigest() != SHA256:
            raise ValueError('已有文件与发布版不符，保留原文件并停止')
        return
    for url in URLS:
        try:
            with urlopen(Request(url, headers={'Accept': 'application/vnd.github.raw+json', 'Accept-Encoding': 'gzip'}), timeout=45) as response:
                stream = gzip.GzipFile(fileobj=response) if response.headers.get('Content-Encoding') == 'gzip' else response
                data = stream.read(1_105_769 + 1)
                if len(data) < 1_105_769:
                    raise OSError(f"下载不完整：{len(data)} / 1105769 字节")
        except (OSError, HTTPException, EOFError) as exc:
            print('下载失败：', exc, file=sys.stderr)
            continue
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise ValueError('下载内容校验失败，不保存、不加载')
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(data)
        return
    raise OSError('无法取得官方构建')


if __name__ == '__main__':
    path = Path.home() / '.artistysm' / 'plugins' / 'bsam-0.5.0' / 'ysm_modeling.js'
    try:
        obtain(path)
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
    print('文件已校验，尚需通过 Blockbench 加载并验证：', path)
