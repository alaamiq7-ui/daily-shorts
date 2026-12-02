# daily-shorts: 3D Cartoon Story Automation Plan

## Product direction

Replace the current stock-footage Shorts concept with original, English-language, cinematic cartoon stories inspired by the visual reference supplied by the channel owner.

The visual world may include both:
- Anthropomorphic fruit and vegetable characters with human-like expressions, bodies, clothing, and roles.
- Original human cartoon characters rendered in a polished 3D animated-film style.

Stories should be child-friendly, warm, easy to follow, and built around friendship, family, school, teamwork, misunderstandings, discovery, and gentle emotional twists. Do not imitate existing copyrighted characters, franchises, or a specific creator's exact designs.

## Target output
- Vertical 9:16 YouTube Short.
- Initial target duration: 35–60 seconds.
- English narration and dialogue, English title and description.
- Original cast and scene designs.
- Captions, suitable sound effects, and licensed/royalty-free background music.
- MP4 plus metadata and a storyboard/asset manifest.
- GitHub Actions uploads the finished files as an artifact.
- YouTube publishing remains OFF by default and must never happen automatically.

## Proposed automated pipeline

1. **Story and screenplay**
   - Keep OpenRouter for story planning.
   - Generate structured JSON: logline, cast, character descriptions, scene list, dialogue/narration, camera direction, and safety/quality checks.
   - Validate JSON and retry invalid generations.
   - Enforce simple natural English and age-appropriate content.

2. **Character bible**
   - Create reusable descriptions: species/type, colors, face, body shape, outfit, personality, and voice.
   - Generate a character reference sheet before scene assets.
   - Store approved reference images and descriptions in the repository or workflow artifact.
   - Reuse references across scenes where the generation service supports image conditioning. Text prompts alone cannot guarantee exact character identity.

3. **Scene artwork**
   - Generate one carefully composed image per storyboard scene.
   - Consider an image-generation API with a documented free quota, such as Cloudflare Workers AI, only after checking current model availability and account limits.
   - Keep provider credentials in GitHub Actions Secrets; never print them in logs.
   - Add provider timeouts, limited retries, rate-limit handling, and clear errors.
   - Do not assume a website's free manual credits can be used through an API.

4. **Animation and motion**
   - Preferred quality path: image-to-video generation through a provider adapter, if a genuinely usable free API quota is available.
   - Important constraint: standard GitHub-hosted Actions runners do not provide a GPU. Open video models such as Wan require substantial GPU memory; running them directly on the standard runner is not a realistic free option.
   - Free fallback: turn generated scene artwork into animated story sequences using FFmpeg/Blender techniques (camera pans, zooms, parallax/layer movement, transitions, timed dialogue cards, and audio-synced cuts). This is automated motion graphics, not full AI-generated character acting.
   - Record which rendering path was used in metadata. Never claim still-image animation is equivalent to full 3D character acting.

5. **Voice and sound**
   - Use Edge TTS for English narration/dialogue initially.
   - Assign consistent voices to recurring characters where possible.
   - Mix narration, dialogue, sound effects, and background music with FFmpeg.
   - Use only music and sound effects with clear reuse rights.

6. **Assembly and quality checks**
   - Render vertical 1080x1920 where practical; use a lower-resolution fallback if the runner cannot complete reliably.
   - Check that the MP4 exists, has non-zero size, has audio and video streams, has the expected aspect ratio, and has a sensible duration.
   - Check that captions and metadata are present.
   - Save short.mp4, meta.json, storyboard.json, and generated assets in the artifact.
   - Fail with a useful diagnostic if any required output is missing.

7. **GitHub Actions orchestration**
   - Keep workflow_dispatch and the existing schedule.
   - Add explicit RENDER_MODE configuration (for example motion_graphics or image_to_video).
   - Default to the reliable no-cost fallback until an image-to-video API is proven to work within a free quota.
   - Keep generation steps modular so one provider can be replaced without rewriting the story, voice, or editing stages.
   - Add a small test mode that generates one scene before attempting a full Short.

## Cost and feasibility guardrails
- The current repository still uses MoneyPrinterTurbo + Pixabay stock footage. This plan describes the intended replacement architecture; it does not mean the workflow has already been converted.
- Cloudflare Workers AI currently documents a daily free allocation of 10,000 Neurons, but that is an image/model inference allowance, not a free video-generation API. Limits and model availability can change.
- Hugging Face Inference Providers currently documents only a small monthly free credit for free accounts; it is not enough to promise ongoing video production.
- Open video models such as Wan can be self-hosted, but require a suitable GPU. Standard GitHub-hosted runners are CPU machines; GPU larger runners require eligible paid GitHub plans.
- Fully automated GitHub execution can be built, but unlimited cinematic AI-generated 3D video for $0 cannot honestly be guaranteed. The no-cost baseline is generated artwork plus automated motion graphics. True AI character animation is an optional provider-dependent upgrade.

## Acceptance criteria before replacing the working workflow
- A test run produces a complete MP4 artifact with English audio and captions.
- The visual style includes both anthropomorphic produce and original human 3D cartoon characters across different stories.
- Character descriptions and references are reused consistently within each story.
- No Pixabay stock-footage dependency remains in the final animation path.
- API failures do not silently fall back to unrelated live-action stock footage.
- All secrets remain hidden.
- YouTube upload remains disabled unless the owner explicitly enables a private test upload.
- Do not remove the current working workflow until the replacement passes an end-to-end test.