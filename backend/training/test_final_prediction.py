import json

from services.final_prediction_service import analyze_phishing_url


test_urls = [

    "https://www.google.com",

    "https://accounts.google.com",

    "https://g00gle.example/login",

    "https://paypa1.example/verify-account",

    "https://example.org/about",

    "invalid-url",

    "ftp://example.com"

]


for url in test_urls:

    print("\n" + "=" * 60)

    print("Testing:", url)

    try:

        result = analyze_phishing_url(url)

        print(json.dumps(result, indent=4))

    except ValueError as error:

        print("Validation Error:", error)


print("\nFinal prediction service testing completed!")