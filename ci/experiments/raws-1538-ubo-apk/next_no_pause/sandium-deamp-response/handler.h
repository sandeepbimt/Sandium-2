#ifndef SANDIUM_DEAMP_RESPONSE_HANDLER_H_
#define SANDIUM_DEAMP_RESPONSE_HANDLER_H_

#include "chrome/browser/sandium_deamp/body_sniffer_url_loader.h"
#include "content/public/browser/web_contents.h"
#include "services/network/public/cpp/resource_request.h"

namespace sandium_deamp {
class Handler final : public sandium_body_sniffer::BodyHandler {
 public:
  Handler(const network::ResourceRequest& request, content::WebContents::Getter getter,
          base::RepeatingCallback<bool(content::WebContents*)> enabled);
  ~Handler() override;
  bool OnRequest(network::ResourceRequest*) override;
  bool ShouldProcess(const GURL&, network::mojom::URLResponseHead*, bool*) override;
  void OnBeforeSending() override {}
  void OnComplete() override {}
  Action OnBodyUpdated(const std::string&, bool) override;
  bool IsTransformer() const override { return false; }
  void Transform(std::string, base::OnceCallback<void(std::string)>) override;
  void UpdateResponseHead(network::mojom::URLResponseHead*) override {}

 private:
  const network::ResourceRequest request_;
  const content::WebContents::Getter getter_;
  const base::RepeatingCallback<bool(content::WebContents*)> enabled_;
  GURL response_url_;
  int pending_entry_id_ = 0;
};
}  // namespace sandium_deamp
#endif
