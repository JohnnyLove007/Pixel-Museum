// Pixel Museum ? bounded, main-thread interface localization.
// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <string>
#include <string_view>
namespace museum::i18n {
// Returned views remain valid until the next load(). Unknown keys return the
// caller's English view, so pass a literal or a string that outlives drawing.
bool load(const std::string& app_root,std::string_view locale);
std::string_view tr(std::string_view english);
// Curatorial music metadata only; unknown keys retain their original spelling.
std::string_view music(std::string_view english);
// Room titles only: preserve named music overrides and the proper-name suffix.
std::string music_room_title(std::string_view english);
std::string_view locale();
std::string_view error();
// Use one ordered list for onboarding, preferences and desktop hit-testing.
inline constexpr int language_count=6;
inline constexpr const char* language_codes[language_count]={"en","it","es","fr","de","pt"};
inline constexpr const char* language_names[language_count]={"English","Italiano","Espa\u00f1ol","Fran\u00e7ais","Deutsch","Portugu\u00eas (Brasil)"};
inline constexpr bool supported(std::string_view locale){
    for(const char*code:language_codes)if(locale==code)return true;
    return false;
}
// This invitation previews the focused language before it is committed.
// Keep it independent of the currently loaded interface dictionary.
inline std::string_view language_choice_heading(int focus){
    constexpr std::string_view headings[language_count]={
        "Choose your language.","Scegli la tua lingua.","Elige tu idioma.",
        "Choisissez votre langue.","W\u00e4hle deine Sprache.","Escolha seu idioma."
    };
    return headings[focus>=0&&focus<language_count?focus:0];
}
}
