把 site/index.html 發佈到 claude.ai。只做下面的步驟，不要改任何檔案，也不要做別的事。

0. 工具還看不到時，先用 ToolSearch 載入：
   select:mcp__claude-artifacts__get_artifact,mcp__claude-artifacts__list_files,mcp__claude-artifacts__publish_files
1. 用 Read 讀 artifact.txt（裡面放網頁連結，空白或沒有連結 = 還沒發佈過），再把 site/index.html 完整讀一遍。
2. 呼叫 mcp__claude-artifacts__publish_files（這一步會問使用者，按允許才會發佈）：
   files = [{"as": "index.html", "path": "<site/index.html 的絕對路徑>"}]
   - 還沒發佈過：title = "Hello"，icon = "hand"，不要給 slug。
   - 發佈過：先呼叫 get_artifact（slug = artifact.txt 的連結）和 list_files，
     再給 slug、base_version = 剛查到的 version、shared_live = 剛查到的 read（是 owner 就不要給）、
     artifact_title = 剛查到的 title。不要給 title。
3. 使用者不允許，或版本衝突：停止，不要重試。

最後用中文說：成功或失敗、網頁連結、版本。第一次發佈時，提醒使用者把連結貼進 artifact.txt。
