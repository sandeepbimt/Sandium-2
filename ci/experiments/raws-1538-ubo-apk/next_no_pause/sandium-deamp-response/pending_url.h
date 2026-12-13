#ifndef SANDIUM_DEAMP_PENDING_URL_H_
#define SANDIUM_DEAMP_PENDING_URL_H_

#include <algorithm>

namespace sandium_deamp {

// A server redirect can recreate the URLLoader and update ResourceRequest.url
// without changing the controller's pending entry URL. Limit admission to
// the exact browser-owned request chain, not an origin or path heuristic.
template <typename Url, typename Range>
bool MatchesPendingNavigation(const Url& pending,
                              const Url& request,
                              const Url& response,
                              const Range& redirects) {
  if (pending.EqualsIgnoringRef(request) ||
      pending.EqualsIgnoringRef(response)) {
    return true;
  }
  return std::ranges::any_of(redirects, [&pending](const Url& member) {
    return pending.EqualsIgnoringRef(member);
  });
}

}  // namespace sandium_deamp

#endif  // SANDIUM_DEAMP_PENDING_URL_H_
