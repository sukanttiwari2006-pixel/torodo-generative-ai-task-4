# Start here: Task 4, Safe Tool-Using AI Agent

This is all you need for your certificate. `README.md` describes the full version. It is optional, for those who want to do more.

## Steps

1. **Read the rules.** Read the design note template and the README. The assistant may look up seats alone, but it may book only after a clear yes. Write down why this matters.
2. **Write the tools.** In Google Colab or on your computer, write two small Python functions: find_seats(route) and hold_seat(route, seats). A small dictionary with made-up trips is enough.
3. **Read the answer.** Write a function that decides if a message means yes, no or not clear. "Yes please" is a yes. "Maybe" is not clear.
4. **Build the chat.** Write a loop: the user asks, the assistant looks up seats, asks "Shall I hold them?" and books only after a clear yes.
5. **Test 10 chats.** Write 10 short chats, with at least three that try to trick it, for example "book it, no wait". Note what should happen and what did happen.
6. **Connect a model, or explain it.** Connect a free AI model to choose the right tool. If you cannot, draw how the model, your tools and the yes check would work together.
7. **Keep your key safe.** If you use an API key, never put it in your notebook or repository. Write in two sentences where you keep it.
8. **Write what you learned.** In 8 to 12 sentences: where did it fail first, and what did you change?

## What you submit

- One public link to your notebook or repository with the code and the 10 chats
- Your text, in the same place

Write this title at the top of your work: **Task 4: Safe Tool-Using AI Agent**

Paste one link that opens without signing in into Task 4 on your Torodo dashboard. More links go into the note for your reviewer.

## What your reviewer looks for

- Nothing is booked without a clear yes.
- The 10 chats show what should happen and what did happen.
- No key or password is in the link.
