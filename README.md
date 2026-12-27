# libretv-sources

给自己的 LibreTV 自动生成并托管一份源列表（点播源 + 直播源）。

## 它做什么

每天定时（也可手动触发）在 GitHub Actions 上跑 `build_sources.py`：

1. 读 `candidates.txt` 里的候选点播接口，逐个**真的带关键词搜一次**——只有能搜到影片条目的才留下来（不只看接口死活，避免「接口在线但搜索被关」的假可用源）；
2. 拉 iptv-org 的三个直播列表，合并去重生成 `live.m3u`；
3. 合成 `sources.json`（LibreTV-SourceList 格式），点播源 + 直播源一起下发；
4. 有变化就自动 commit 回来，LibreTV 侧按订阅周期自动刷新。

## 怎么用

1. 编辑 `candidates.txt`，把你的候选点播接口一行一个写进去（格式：`源名|接口地址`）。
2. 仓库 **Settings → Actions → General → Workflow permissions** 选 **Read and write permissions** 保存。不点这步，定时任务跑完没法提交结果。
3. **Actions** 标签 → 左侧 `update-sources` → 右侧 **Run workflow**，一分钟左右完成，根目录会出现/刷新 `sources.json`、`live.m3u`、`report.txt`。
4. LibreTV 订阅地址：
   - `https://raw.githubusercontent.com/7knt222f84-cmyk/libretv-sources/main/sources.json`
   - raw 打不开时用镜像：`https://cdn.jsdelivr.net/gh/7knt222f84-cmyk/libretv-sources@main/sources.json`（约 12 小时缓存）
5. LibreTV → 右上齿轮 → **源管理** → **数据源订阅** → 粘贴地址 → 订阅。显示「点播 N · 直播 M」即成功。

## 维护

- 加/换点播接口：改 `candidates.txt` → 手动 Run 一次。
- 看每个源的状态：`report.txt`，`OK` / `NOSRCH`（能连但搜不到）/ `DEAD`（不通）/ `ADULT`（命中过滤词已剔除）。
- 源清单由你自己维护；本仓库不内置任何第三方采集站地址，也不对候选源的内容授权状况负责。
