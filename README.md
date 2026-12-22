# healthcare-api-assessment
A coding assessment I did to apply for a job at Ksense. I was tasked with accessing a GET API, accepting a JSON result, validating it, performing some logical operations on it, and returning a result to a POST API.

## AI usage
I used Anthropic Claude Code extensively. Claude wrote the models.py file, the test_main.py file, and the submit.py file (though I made edits). Claude also designed most of the main.py file, though I carefully looked over the code and rewrote several sections that I wanted to make sure were done a certain way. For instance, Claude originally wrote a function with more than one return value. That didn't look very clean to me, so I rewrote it so that we only needed one return value.

## How I verified this
1. I worked with Claude to write with the utmost care. I examined every line in main.py to make sure that it logically fulfilled its purpose.
2. I gave the entire file to Claude and asked it to look over it.
3. I asked Claude to write tests for it (see test_main.py), then I examined and ran the tests.
4. Finally, I took the response from the API and put it in an excel document and performed the task entirely by hand. I checked my results against the results my code gave.
5. Lastly, I POST-ed the result to the relevant API endpoint. I knew I only had three chances to provide the correct result. It was two more than I needed.

## What I would change in the future
Currently, if the code throws an error, it simply breaks. If this were a real production environment, I would be sorely tempted to add a more UI-friendly error resolution process. Also, Claude made some assumptions about valid inputs. For example, body temperature can only be between 90 and 110 degrees Fahrenheit - I would want to verify that with a healthcare professional.
