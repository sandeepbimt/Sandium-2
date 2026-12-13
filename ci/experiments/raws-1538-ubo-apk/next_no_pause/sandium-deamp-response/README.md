# Sandium response-body De-AMP
The four body_sniffer files are derived from brave/brave-core v1.100.62
(components/body_sniffer), with MPL 2.0 retained, a renamed namespace, bounded
pass-through, and no dependence on Brave startup, preferences, or networking.
Sandium owns handler.cc and amp_head.h. The handler uses the regular protected
navigation path and does not add request headers, prefetch the target, or
replace arbitrary cross-origin URLs. Oppo acceptance remains separate.
