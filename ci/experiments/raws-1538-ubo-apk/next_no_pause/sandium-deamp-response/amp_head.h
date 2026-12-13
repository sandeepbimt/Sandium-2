#ifndef SANDIUM_DEAMP_AMP_HEAD_H_
#define SANDIUM_DEAMP_AMP_HEAD_H_

#include <cstddef>
#include <optional>
#include <string_view>

namespace sandium_deamp {
inline constexpr size_t kAmpHeadLimit = 192 * 1024;
inline constexpr size_t kMarkerLimit = 4096;

struct Scan {
  bool amp = false;
  bool done = false;
  std::optional<std::string_view> canonical;
};

inline bool Space(char x) {
  return x == ' ' || x == '\n' || x == '\t' || x == '\r' || x == '\f';
}
inline char Lower(char x) { return x >= 'A' && x <= 'Z' ? x + ('a'-'A') : x; }
inline bool Is(std::string_view x, std::string_view y) {
  if (x.size() != y.size()) return false;
  for (size_t i = 0; i < x.size(); ++i) if (Lower(x[i]) != y[i]) return false;
  return true;
}
inline bool Starts(std::string_view x, std::string_view y) {
  return Is(x.substr(0, y.size()), y);
}

enum class Boilerplate { kSkipped, kNeedMore, kReject };

// Allow only the AMP fallback stylesheet, never scan a noscript subtree for
// canonicals. Refuse other markup in this block rather than guess HTML parsing.
inline Boilerplate SkipAmpBoilerplate(std::string_view input, size_t& i) {
  constexpr std::string_view kStyle[] = {
      "<style amp-boilerplate>", "<style amp-boilerplate=\"\">",
      "<style amp-boilerplate=''>"};
  constexpr size_t kBlockLimit = 4096;
  const size_t start = i;
  auto partial = [](std::string_view have, std::string_view expected) {
    return have.size() < expected.size() &&
           Is(have, expected.substr(0, have.size()));
  };
  auto skip_space = [&] {
    while (i < input.size() && Space(input[i])) ++i;
  };
  skip_space();
  bool opened = false;
  for (auto tag : kStyle) {
    if (Starts(input.substr(i), tag)) {
      i += tag.size();
      opened = true;
      break;
    }
    if (partial(input.substr(i), tag)) return Boilerplate::kNeedMore;
  }
  if (!opened || i - start >= kBlockLimit) return Boilerplate::kReject;
  size_t end = input.find('<', i);
  if (end == input.npos) {
    return input.size() - start < kBlockLimit ? Boilerplate::kNeedMore
                                             : Boilerplate::kReject;
  }
  if (end - start >= kBlockLimit) return Boilerplate::kReject;
  constexpr std::string_view kCloseStyle = "</style>";
  constexpr std::string_view kCloseNoScript = "</noscript>";
  i = end;
  if (partial(input.substr(i), kCloseStyle)) return Boilerplate::kNeedMore;
  if (!Starts(input.substr(i), kCloseStyle)) return Boilerplate::kReject;
  i += kCloseStyle.size();
  skip_space();
  if (i - start >= kBlockLimit) return Boilerplate::kReject;
  if (partial(input.substr(i), kCloseNoScript)) return Boilerplate::kNeedMore;
  if (!Starts(input.substr(i), kCloseNoScript)) return Boilerplate::kReject;
  i += kCloseNoScript.size();
  return Boilerplate::kSkipped;
}

inline Scan ScanHead(std::string_view input) {
  input = input.substr(0, kAmpHeadLimit);
  Scan out;
  bool html = false, head = false;
  size_t i = input.starts_with("\xef\xbb\xbf") ? 3 : 0;
  auto skip_space = [&] { while (i < input.size() && Space(input[i])) ++i; };
  auto finish = [&] { out.done = true; return out; };
  for (;;) {
    if (!html && i >= kMarkerLimit) return finish();
    skip_space();
    if (i == input.size()) return out;
    if (input[i] != '<') return finish();
    const size_t tag_start = i;
    if (input.substr(i).starts_with("<!--")) {
      size_t end = input.find("-->", i + 4);
      if (end == input.npos) return out;
      i = end + 3;
      continue;
    }
    if (!html && Starts(input.substr(i), "<!doctype ")) {
      size_t end = input.find('>', i + 10);
      if (end == input.npos) return out;
      i = end + 1;
      continue;
    }
    ++i;
    if (i == input.size()) return out;
    if (input[i] == '/') return finish();
    const size_t name_start = i;
    while (i < input.size() && !Space(input[i]) && input[i] != '>' && input[i] != '/') ++i;
    if (i == input.size()) return out;
    const auto tag = input.substr(name_start, i - name_start);
    if (!html && !Is(tag, "html")) return finish();
    if (html && !head && !Is(tag, "head")) return finish();
    if (head && !(Is(tag,"meta") || Is(tag,"link") || Is(tag,"script") || Is(tag,"style") ||
                  Is(tag,"title") || Is(tag,"noscript"))) return finish();
    unsigned amp = 0, rel_count = 0, href_count = 0;
    std::string_view rel, href;
    for (;;) {
      skip_space();
      if (i == input.size()) return out;
      if (input[i] == '>') { ++i; break; }
      if (input.substr(i).starts_with("/>")) { i += 2; break; }
      const size_t a = i;
      while (i < input.size() && !Space(input[i]) && input[i] != '=' &&
             input[i] != '>' && input[i] != '/' && input[i] != '<') ++i;
      if (a == i) return finish();
      const auto key = input.substr(a, i-a);
      skip_space();
      if (i == input.size()) return out;
      std::string_view value;
      if (input[i]=='=') {
        ++i; skip_space();
        if (i == input.size()) return out;
        const char quote = input[i] == '\'' || input[i] == '"' ? input[i++] : '\0';
        const size_t start = i;
        if (quote) {
          i = input.find(quote, i);
          if (i == input.npos) return out;
        } else {
          while (i < input.size() && !Space(input[i]) && input[i] != '>') ++i;
          if (i == input.size()) return out;
        }
        value = input.substr(start, i-start);
        if (quote) ++i;
      }
      // Publishers may serialize the boolean attribute with its own name.
      if ((Is(key, "amp") || key == "⚡") &&
          (value.empty() || Is(value, "true") ||
           (Is(key, "amp") && value == "amp"))) {
        ++amp;
      }
      if (Is(key,"rel")) { ++rel_count; rel = value; }
      if (Is(key,"href")) { ++href_count; href = value; }
    }
    if (!html) {
      if (amp != 1 || i > kMarkerLimit) return finish();
      html = out.amp = true;
    } else if (!head) {
      head = true;
    } else if (Is(tag,"link") && Is(rel,"canonical")) {
      if (rel_count == 1 && href_count == 1 && !href.empty()) out.canonical = href;
      return finish();
    } else if (Is(tag, "noscript")) {
      if (!Is(input.substr(tag_start, i - tag_start), "<noscript>")) return finish();
      switch (SkipAmpBoilerplate(input, i)) {
        case Boilerplate::kSkipped: break;
        case Boilerplate::kNeedMore: return out;
        case Boilerplate::kReject: return finish();
      }
    } else if (Is(tag,"script") || Is(tag,"style") || Is(tag,"title")) {
      for (;;) {
        i = input.find('<', i);
        if (i == input.npos) return out;
        if (input.substr(i).starts_with("</") &&
            Is(input.substr(i+2,tag.size()),tag)) {
          const size_t next = i+2+tag.size();
          if (next >= input.size()) return out;
          if (Space(input[next]) || input[next]=='>') {
            i = input.find('>', next);
            if (i == input.npos) return out;
            ++i;
            break;
          }
        }
        ++i;
      }
    }
  }
}
}  // namespace sandium_deamp

#endif
