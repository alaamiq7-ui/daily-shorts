daily-short
on:
  schedule:
    - cron: "0 12 * * *"   # every day 12:00 UTC
  workflow_dispatch: {}     # lets you run it by hand to test

jobs:
  make-short:
    runs-on: ubuntu-latest
    timeout-minutes: 60
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: System packages
        run: |
          sudo apt-get update
          sudo apt-get install -y ffmpeg imagemagick
          # allow ImageMagick to read text files (subtitle rendering)
          sudo sed -i 's/rights="none" pattern="@\*"/rights="read|write" pattern="@*"/' /etc/ImageMagick-6/policy.xml || true

      - name: Get MoneyPrinterTurbo
        run: |
          git clone --depth 1 https://github.com/harry0703/MoneyPrinterTurbo.git
          cd MoneyPrinterTurbo
          pip install -r requirements.txt
          cp config.example.toml config.toml
          sed -i 's|^llm_provider.*|llm_provider = "openai"|' config.toml
          sed -i "s|^openai_api_key.*|openai_api_key = \"${OPENROUTER_API_KEY}\"|" config.toml
          sed -i 's|^openai_base_url.*|openai_base_url = "https://openrouter.ai/api/v1"|' config.toml
          sed -i 's|^openai_model_name.*|openai_model_name = "openrouter/free"|' config.toml
          sed -i 's|^video_source.*|video_source = "pixabay"|' config.toml
          sed -i "s|^pixabay_api_keys.*|pixabay_api_keys = [\"${PIXABAY_API_KEY}\"]|" config.toml
          sed -i 's|^subtitle_provider.*|subtitle_provider = "edge"|' config.toml
        env:
          OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
          PIXABAY_API_KEY: ${{ secrets.PIXABAY_API_KEY }}

      - name: Start MoneyPrinterTurbo API
        run: |
          cd MoneyPrinterTurbo
          nohup python main.py > ../mpt.log 2>&1 &
          for i in $(seq 1 30); do curl -s http://127.0.0.1:8080/docs > /dev/null && break; sleep 3; done

      - name: Generate the short
        run: python scripts/generate.py
        env:
          OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}

      - name: Save result
        uses: actions/upload-artifact@v4
        with:
          name: short-${{ github.run_number }}
          path: output/
      - name: Server log (if something failed)
        if: failure()
        run: tail -n 100 mpt.log
