# Booking App

A small booking app built with **Next.js**, **React** and **TypeScript**. Users pick a date and a time slot, and the app blocks slots that are already taken.

**Live demo:** [https://booking-app-demo.vercel.app](https://booking-app-demo.vercel.app)

## Features

- Pick a date and a free time slot
- Prevent double bookings
- Cancel a booking
- End-to-end tests with Playwright (25 tests)

## Getting started

```bash
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

## Tests

```bash
npx playwright install chromium
npm test
```

## Project structure

```
app/          Next.js app router pages
tests/        Playwright end-to-end tests
```

## Tech stack

- TypeScript
- Node.js
- React 18
- Next.js 14
- Playwright

## License

MIT
