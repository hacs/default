import asyncio
import os

from aiogithubapi import GitHubAPI, GitHubException, GitHubNotFoundException

TOKEN = os.getenv("GITHUB_TOKEN")


async def check():
    repo = os.environ["REPOSITORY"]
    print("Information: https://hacs.xyz/docs/publish/include#check-releases")
    try:
        async with GitHubAPI(TOKEN) as github:
            await github.generic(f"/repos/{repo}/releases/latest")
            print(f"'{repo}' has releases")

    except GitHubNotFoundException:
        exit(f"::error::'{repo}' has no releases that aren't prereleases")
    except GitHubException as e:
        exit(f"::error::{e}")

if __name__ == "__main__":
    asyncio.get_event_loop().run_until_complete(check())
