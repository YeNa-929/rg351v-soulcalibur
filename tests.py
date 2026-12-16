"""Run with python tests.py. --sdl requires SDL2, SDL2_ttf and a dummy video driver."""
import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "pilastube"))
import rg351v as rg
import yt_extras as y
from functools import reduce
from unittest.mock import Mock

for keys, expected in (("ㅎㅏㄴㄱㅜㄱㅇㅓ","한국어"), ("ㄱㅗㅏㅇㅣㄹ","과일"),
                       ("ㄷㅏㄹㄱㅇㅣ","닭이"), ("ㅇㅣㄹㄱㅓ","일거"), ("ㅇㅣㄹㄱㅇㅓ","읽어"), ("ㄲㅗㅊ","꽃")):
    assert reduce(rg.append_key, keys, "") == expected
assert y.DEFAULT_PREFS["quality"] == "360p"
assert y.DEFAULT_PREFS["video_codec"] == "Auto"
assert y.DEFAULT_PREFS["subtitles"] == "Off"
formats = [dict(url=str(n), height=n, vcodec="avc1", acodec="aac") for n in (240,360,480,720)]
info = {"formats": formats}
for quality, height in (("360p",360),("480p",480),("720p",480),("240p",240)):
    assert y.select_formats(info,quality)[2] == height
    assert info["_pilastube_muxed_video"]
assert not y.select_formats({"formats":formats[-1:]}, "480p")[0]
assert not y.select_formats({"formats":[dict(url="a",acodec="aac")]})[0]
info["formats"] = [dict(formats[1], acodec="none"),dict(url="a",acodec="aac")]
assert y.select_formats(info,"360p")[:2] == ("360","a")
assert not info["_pilastube_muxed_video"]
pad = Mock()
pad.SDL_NumJoysticks.return_value = 2
pad.SDL_JoystickGetDeviceGUID.side_effect = [b"0"*32,b"03002758091200000031000011010000"]
pad.SDL_JoystickGetGUIDString.side_effect = lambda guid,buf,n:setattr(buf,"value",guid)
pad.SDL_GameControllerAddMapping.return_value = 1
assert rg.controller_index(pad,print) == 1
assert b"lefttrigger:b10" in pad.SDL_GameControllerAddMapping.call_args.args[0]
print("Hangul, stream selection, controller mapping OK")

if "--sdl" in sys.argv:
    os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    import PilasTube as p
    app = p.PilasTubeApp()
    try:
        assert (p.SCREEN_WIDTH,p.SCREEN_HEIGHT) == (640,480)
        app.action_search()
        app.korean = True
        for key in "ㅎㅏㄴㄱㅡㄹ":
            app.keyboard_row,app.keyboard_col = next((i,row.index(key)) for i,row in enumerate(rg.KEYS) if key in row)
            app.handle_keyboard_select()
        assert app.search_query == "한글"
        app.render()
        assert app.brand_texture
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            original = app.prefs
            app.prefs = y.Preferences(os.path.join(tmp, "test.txt"))
            app.prefs.set("quality","240p")
            app._apply_theme()
            app.search_active = False
            app.current_nav = p.NAV_SETTINGS
            app.settings_pane, app.settings_section = "left", 0
            app.settings_dir("down")
            app.settings_dir("right")
            app.settings_dir("down")
            assert app._current_setting_row()[2] == "theme"
            app.settings_select()
            app.settings_dir("down")
            app.render()
            app.settings_back()
            assert app.theme == "GEN TUBE"
            for direction, theme in [("down","WIGE TUBE"),("up","GEN TUBE")]:
                app.settings_select()
                app.settings_dir(direction)
                app.settings_select()
                app.render()
                assert app.theme == theme and app.brand_texture
                loaded = y.Preferences(app.prefs.path)
                assert loaded.get("theme")==theme and loaded.get("quality")=="240p"
            app.prefs = original
            app._apply_theme()
            app.current_nav = p.NAV_SEARCH
            print("Theme picker, cancel, switching and persistence OK")
        app.search_active = False
        app.is_playing = True
        app.player_seek = Mock()
        ev = p.sdl2.SDL_Event()
        ev.type = p.SDL_CONTROLLERAXISMOTION
        for axis,amount in [(4,-30),(5,30)]:
            ev.caxis.axis,ev.caxis.value = axis,32000
            app._handle_event_impl(ev)
            app.player_seek.assert_called_with(amount)
        ev.type = p.SDL_CONTROLLERBUTTONDOWN
        for button,menu in [(p.SDL_CONTROLLER_BUTTON_X,"quality"),(p.SDL_CONTROLLER_BUTTON_Y,"speed"),(p.SDL_CONTROLLER_BUTTON_START,"options")]:
            app.player_menu = None
            ev.cbutton.button = button
            app._handle_event_impl(ev)
            assert app.player_menu == menu
        print("640x480, Korean search, SDL player events OK")
    finally:
        app.is_playing = False
        app.cleanup()

