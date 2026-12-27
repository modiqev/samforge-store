# icons

One folder per package id, one file inside it:

    apps/com.samforge.rabta/icon.png

512x512 PNG, square, no transparency needed. The refresh script only writes an
`icon` path into store.json when the file exists, so a missing icon is not an
error: the app falls back to the package initial.
