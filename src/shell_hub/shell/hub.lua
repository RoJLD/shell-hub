-- shell-hub for cmd.exe with Clink (1.2.34 or newer).
-- Save it where Clink loads its scripts:
--   hub shell-init clink > "%LOCALAPPDATA%\clink\hub.lua"
-- Ctrl+G opens the picker; what is typed on the line is the search.
-- The chosen command is placed on the line, never run.
function hub_pick(rl_buffer)
    -- The line goes through the environment: cmd would change quotes and percent signs in an argument.
    local before = os.getenv("HUB_QUERY")
    os.setenv("HUB_QUERY", rl_buffer:getbuffer())
    rl_buffer:beginoutput()
    local pipe = io.popen("hub pick --shell cmd")
    local picked = pipe and pipe:read("*a") or ""
    if pipe then pipe:close() end
    os.setenv("HUB_QUERY", before)
    picked = picked:gsub("[\r\n]+$", "")
    if picked ~= "" then
        rl_buffer:beginundogroup()
        rl_buffer:remove(1, rl_buffer:getlength() + 1)
        rl_buffer:insert(picked)
        rl_buffer:endundogroup()
    end
    rl_buffer:refreshline()
end
rl.describemacro([["luafunc:hub_pick"]], "Pick a shell-hub recipe")
rl.setbinding([["\C-g"]], [["luafunc:hub_pick"]])
