# 我自己的 best-cf-ips
照 LancelotRar/best-cf-ips 的格式, 自己扫、自己更新的 Cloudflare 优选 IP 清单。
原仓库 Fork 了也没用 —— 它里面没有扫描代码, 只有 txt 成品。
这份模板补上了缺的那块: XIU2/CloudflareSpeedTest 测速 + GitHub Actions 每 6 小时自动跑 + scripts/convert.py 转成同款 txt。
成品格式: # 20 best cf ips scanned at 2026-11-28 08:10, 然后 172.64.229.58:443#JP
每 6 小时更新, 按延迟从低到高排, top20/50/100/200/400 向上包含, 选一档就行。
用的时候把 raw 链接贴进 edgetunnel 的“自定义优选”或 cfnew 的“优选 IP 来源 URL”: https://raw.githubusercontent.com/YYkeep/my-best-cf-ips/main/best-cf-ip-scanned-top50.txt
启用步骤: 1. 文件已传好 2. 仓库 Settings → Actions → General → Workflow permissions → 选 Read and write permissions, 保存 3. Actions → scan cf ips → Run workflow 手动跑一次。
注意: GitHub Actions 的免费机子在海外, 它测出来的低延迟是对那个机房而言的, 不是对你家电信宽带的低延迟。想真正优选电信, 得在电信网络里测。
