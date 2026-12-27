from services.explainability import explain_url

import json


test_urls = [

    "https://www.google.com",

    "https://accounts.google.com",

    "https://g00gle.example/login",

    "https://paypa1.example/verify-account"

]


for url in test_urls:

    print("\n" + "=" * 60)

    result = explain_url(url)

    result.pop("all_contributions")

    print(json.dumps(result, indent=4))


print("\nSHAP explainability test completed!")