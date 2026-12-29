# Use Tayf with AI assistants (MCP)

[Türkçe](yapay-zeka.md) · [Home](../README.md)

Apps that support MCP, such as Claude, can use Tayf in the background. The assistant looks at a photo, adjusts its light and color, removes the background or an unwanted object, upscales it, fills in a template or makes a PDF. It sees the result of every step as an image and can correct it. Tayf also includes a photo editing guide with sources on 15 subjects, such as portraits, landscapes, food and old photos, and the assistant reads the part that fits the photo before editing. The Tayf window does not open.

For Claude Code (change the paths to match yours):

```powershell
claude mcp add --scope user tayf -- "$env:LOCALAPPDATA\Programs\Tayf\Tayf.exe" --mcp "$HOME\Pictures"
```

For apps that use a settings file:

```json
{"mcpServers": {"tayf": {"command": "C:\\Tayf\\Tayf.exe", "args": ["--mcp", "C:\\Photos"]}}}
```

## Work in the open window

Turn on **Tools > Let AI work in this window**. The assistant can then see and edit the work you have open in Ayzıt, Ülgen, Tulpar, Ulukayın, Umay, Akana and Korkut while you watch.

- One **Ctrl+Z** undoes each change. The exception is improving photo quality, which writes a new file next to the photo.
- Photo settings are saved next to the photo as usual. In Ülgen, Tulpar, Ulukayın and Akana, saving is up to you.
- Permission is off every time Tayf starts. Until you turn it on, AI tools on your computer can only tell that Tayf is open.
- The assistant cannot move or delete locked items.
- In Akana it draws flowcharts, mind maps and notes, connects shapes with arrows, and tidies up a messy board.
- In Korkut it adds channels, notes, rhythms, arrangement and effects, but it cannot hear the sound. You have to tell it how the music sounds.

## What to know

- For files, it only works in the folders you list after `--mcp`. You can list more than one. If you allow the open window, it can also see the work open there, even when that work is outside these folders.
- It does not overwrite your original photos and does not delete files.
- Tayf itself does not go online for this, but the images the assistant looks at are sent to the AI service you use.
- Close the AI app before you update Tayf. A Tayf running in the background locks its files.
