#ifndef SANDIUM_DEAMP_PUBLISHER_ORIGIN_H_
#define SANDIUM_DEAMP_PUBLISHER_ORIGIN_H_

#include <string_view>

namespace sandium_deamp {

template <typename Url>
bool IsConventionalPublisherHop(const Url& source,
                                const Url& target,
                                std::string_view source_domain,
                                std::string_view target_domain) {
  auto public_https = [](const Url& url) {
    return url.is_valid() && url.SchemeIs("https") && !url.has_port() &&
           !url.has_username() && !url.has_password() && !url.has_query();
  };
  if (source_domain.empty() || source_domain != target_domain ||
      !public_https(source) || !public_https(target) || target.has_ref() ||
      source.path() == "/" || source.path() != target.path()) {
    return false;
  }
  const auto a = source.host();
  const auto b = target.host();
  return a.starts_with("amp.") && b.starts_with("www.") &&
         a.substr(4) == source_domain && b.substr(4) == target_domain;
}

}  // namespace sandium_deamp

#endif  // SANDIUM_DEAMP_PUBLISHER_ORIGIN_H_
