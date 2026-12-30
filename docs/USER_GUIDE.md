# User guide

RoboDocs answers your questions about ROS 2, Nav2, Gazebo, Isaac Lab and other robotics tools. It takes the answer from their official documentation and shows where each fact comes from. It does not see your code, does not run anything and does not search the internet.

## Quick start

1. Sign in.
2. In the question box, pick your ROS 2 version and your tools.
3. Type your question and press Enter.
4. Click a number like [1] in the answer to read the page that it comes from.

## 1. Sign in

1. Open the address that you got from the administrator. On a server that you reach over SSH, first open the tunnel described in the [developer guide](DEVELOPER_GUIDE.md#install) and then go to http://localhost:8090.
2. Enter your user name and password. If you use a second factor, also enter the six-digit code from your authenticator app. If you lost your phone, use one of your recovery codes. Each of them works only once.
3. No account yet? Click **Request one** on the sign-in page and fill in the form. You can sign in once an administrator approves it.

## 2. Pick your tools

Click **All documentation** in the question box and pick your ROS 2 version and the other tools you use. RoboDocs then looks only in their documentation, so the answer fits your versions. If you pick nothing, it looks everywhere. If your question names a tool you did not pick, for example Humble, a button such as **Use ROS 2 Humble?** appears, and one click adds it.

![Selection of the versions and tools in the question box](images/pick-tools.png)

## 3. Ask and read the answer

1. Ask a concrete question and name the function, parameter or tool. Enter sends it, Shift and Enter start a new line.
2. The answer appears while it is written. The square button stops it.
3. Click a number like [2] or a title under the answer. The page of the documentation opens on the right with the passage marked. The link at its top leads to the original page, and Esc closes it.
4. If the documentation has no answer, RoboDocs tells you so and does not guess. If it covers only part of your question, the answer says which part is missing.
5. Compare code with the cited page before you run it.

![An answer with numbered citations and the list of its sources](images/answer-sources.png)

## 4. Ask a follow-up question

You can ask a short follow-up in the same chat, for example *and in Humble?*. RoboDocs turns it into a full question before it searches and shows this question in the line under yours. Check that it still means what you wanted. For a new topic, click **New chat**. Your old chats are on the left, where you can open and delete them. A search field appears when there are more than five.

## 5. Get help with an error

Click the three dots in the question box, choose **My text is an error log**, paste the part of the log with the error and send it. You get a likely cause, a way to check it, a fix and the sources. It is a starting point and not a diagnosis. Remove passwords and personal data from the log first.

## 6. See how an answer was made

Open **Details** under an answer. It shows which tools were searched, which passages the model got, how long each step took, what the checks found and the exact prompt. Look at **Code names** there. A name that is *not verified* was not found in the documentation, so check it before you use it. In old chats a part of these details is no longer available.

## 7. Rate an answer

Click the thumb up or the thumb down under an answer. After that you can also write a short comment, for example what was wrong. This shows the administrator where the documentation is missing something.

## 8. Compare with an answer without documentation

Click the three dots and choose **Answer without documentation**. The same model then answers from memory, without sources. This shows why the documentation is needed, so do not rely on such an answer.

## 9. Look something up yourself

On **Sources** you can search the same passages that RoboDocs reads and see which tools and versions it knows. **Results** shows how well RoboDocs did in the tests and what it cannot do. You can open both pages without an account.

## 10. Your account

Click your name at the top right.

- **Two-factor authentication.** Click **Set up**, scan the QR code with an authenticator app and type in the code it shows. Then save the ten recovery codes somewhere safe, because you see them only once.
- **Change password.** You need your current password.
- **Answer settings.** You can pick another answer model if one is running, the number of passages, the temperature and the length of the answers. The settings hold for all your following questions, and **Back to defaults** resets them. Leave thinking off, because it makes answers several times slower.

## 11. For administrators

The entry **Administration** in the menu appears only for administrators. You need your own second factor for the actions, and risky ones ask for your password again.

- **Requests.** Approve or reject the people who wait for an account.
- **Users.** Create accounts with the field above the list. The three dots next to a user switch an account off and on, change the role, reset the password or the second factor, sign the user out or delete the account.
- **Activity.** See who signed in, who was locked out and what every administrator did.
- **Operation.** See the number of requests, the response times, the refusals and the errors of the last hour, day or week.
