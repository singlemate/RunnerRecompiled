on run
    set resourcePath to POSIX path of (path to me)
    set launchPath to resourcePath & "/Contents/Resources/RunnerBuilder/RunnerBuilder.command"
    if not ((do shell script "if test -x /opt/homebrew/bin/brew || test -x /usr/local/bin/brew; then echo yes; else echo no; fi") is "yes") then
        set choice to display dialog "RunnerBuilder uses Homebrew to install missing build tools. Install Homebrew and reopen RunnerBuilder, or continue if your tools are already installed." buttons {"Cancel", "Homebrew", "Continue"} default button "Homebrew" with title "RunnerBuilder"
        if button returned of choice is "Homebrew" then
            open location "https://brew.sh/"
            return
        end if
    end if
    do shell script "/usr/bin/open -a Terminal " & quoted form of launchPath
end run
