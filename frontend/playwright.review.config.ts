import { defineConfig } from '@playwright/test'
import base from './playwright.config'

export default defineConfig({
  ...base,
  testDir:'review',
  timeout:240_000,
  expect:{timeout:12_000},
  outputDir:'../review/test-results',
})
