"""RG351V input and Korean on-screen keyboard. MPL-2.0."""
import ctypes

KEYS = [list(row) for row in ("ㄲㄸㅃㅆㅉㅒㅖㅐㅔ", "ㅂㅈㄷㄱㅅㅛㅕㅑㅗㅓ", "ㅁㄴㅇㄹㅎㅏㅣㅜㅡ", "ㅋㅌㅊㅍㅠ")]
INITIAL = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
VOWEL = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
FINAL = " ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"
JOIN = dict(zip("ㅗㅏ ㅗㅐ ㅗㅣ ㅜㅓ ㅜㅔ ㅜㅣ ㅡㅣ ㄱㅅ ㄴㅈ ㄴㅎ ㄹㄱ ㄹㅁ ㄹㅂ ㄹㅅ ㄹㅌ ㄹㅍ ㄹㅎ ㅂㅅ".split(),
                "ㅘㅙㅚㅝㅞㅟㅢㄳㄵㄶㄺㄻㄼㄽㄾㄿㅀㅄ"))
SPLIT = {v: k for k, v in JOIN.items()}


def syllable(first, vowel, last=" "):
    return chr(0xac00 + (INITIAL.index(first)*21 + VOWEL.index(vowel))*28 + FINAL.index(last))


def append_key(text, key):
    if not text or key not in INITIAL + VOWEL:
        return text + key
    prev, head = text[-1], text[:-1]
    if prev in INITIAL and key in VOWEL:
        return head + syllable(prev, key)
    if "가" <= prev <= "힣":
        lv, end = divmod(ord(prev)-0xac00, 28)
        first, vowel, last = INITIAL[lv//21], VOWEL[lv%21], FINAL[end]
        if key in VOWEL:
            if end:
                left, right = SPLIT.get(last, " " + last)
                return head + syllable(first, vowel, left) + syllable(right, key)
            if vowel + key in JOIN:
                return head + syllable(first, JOIN[vowel + key])
        elif not end and key in FINAL:
            return head + syllable(first, vowel, key)
        elif last + key in JOIN:
            return head + syllable(first, vowel, JOIN[last + key])
    return text + key


def controller_index(sdl, log):
    for idx in range(sdl.SDL_NumJoysticks()):
        buf = ctypes.create_string_buffer(33)
        sdl.SDL_JoystickGetGUIDString(sdl.SDL_JoystickGetDeviceGUID(idx), buf, 33)
        guid = buf.value.decode("ascii")
        log("pad %d GUID %s" % (idx, guid), "SDL")
        if guid[8:24] == "0912000000310000":
            mapping = (guid + ",RG351V OSH,a:b0,b:b1,x:b2,y:b3,start:b6,back:b7,"
                       "leftshoulder:b4,rightshoulder:b5,lefttrigger:b10,righttrigger:b11,"
                       "dpup:h0.1,dpright:h0.2,dpdown:h0.4,dpleft:h0.8,"
                       "leftstick:b8,leftx:a0~,lefty:a1~,platform:Linux,")
            rc = sdl.SDL_GameControllerAddMapping(mapping.encode("ascii"))
            log("RG351V mapping result %d" % rc, "SDL")
            return idx
    return next((i for i in range(sdl.SDL_NumJoysticks()) if sdl.SDL_IsGameController(i)), 0)
