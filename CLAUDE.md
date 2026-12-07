# comfyui-devenv

ComfyUI を docker compose で動かす環境と、自作のワークフロー。ワークフローの一覧、フォルダの役割、コマンドの使い方は README.md にあるので、作業前に読む。

## 動かし方

- ComfyUI は compose の `comfyui` コンテナで動き、ホストの `http://localhost:8188` に出している
- ホストの Windows には Python がない。スクリプトはコンテナの中で動かす

  ```bash
  MSYS_NO_PATHCONV=1 docker exec -w /workspaces/comfyui-devenv comfyui make validate
  ```

  Git Bash から `docker exec` するときは `MSYS_NO_PATHCONV=1` を付ける（付けないと `/workspaces/...` が Windows のパスに書き換わる）

- ComfyUI の起動と停止はユーザーがする。止まっていたら起動し直してもらう

## ワークフローを使う・直す

- 実行は `make run`（`scripts/run_workflow.py`）。試しに出すときは `--no-eagle` を付けて Eagle に送らない。出力は `runs/` に入るので、Read で見て確かめる
- ワークフローを直すときは `workflows/`（UI 形式、原本）を直し、README の手順で `workflows-api/` を書き出し直す。`workflows-api/` だけを直すと、次の書き出しで消える
- 新しく組むときは `/api/object_info` でノードの入力と選べる値を確かめてから書き、`make validate` か `--dry-run` で確かめる
- UI 形式の JSON は、モデル名のような文字列をそのまま置き換えるときだけ直接書き換える。`widgets_values` は順番で並んでいて、構造を変えると壊しやすい
- checkpoint を指定して出すときは、`checkpoint-settings.json` のサンプラー、CFG、ステップ、サイズなどを使う。載っていない checkpoint は、Civitai の使っている版のページ（説明と見本画像のサイズ）を読んで足してから使う。LoRA Manager の `.metadata.json` の説明だけで決めない

## 公開リポジトリ

このリポジトリは公開している。トークン、API キー、LAN の IP をワークフローやスクリプトに書かない。Eagle のトークンは `.env` の `EAGLE_TOKEN` に置く。コミットの前に `git diff --cached` で確かめる。
