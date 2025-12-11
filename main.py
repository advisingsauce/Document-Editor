import os
import pickle
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.errors import HttpError
from slugify import slugify
import time
import json


# Define your OAuth scopes (Make sure they are correct)
SCOPES = ['https://www.googleapis.com/auth/documents', 'https://www.googleapis.com/auth/drive']

#Checks for authentication and valid credentials
def authenticate_gdocs():
    creds = None
    
    # Check if 'token.pickle' exists and is valid
    if os.path.exists('token.pickle'):
        print("Token file found, loading credentials...")
        try:
            with open('token.pickle', 'rb') as token:
                creds = pickle.load(token)
            if creds and creds.valid:
                print("Credentials are valid.")
            elif creds and creds.expired and creds.refresh_token:
                print("Credentials expired, refreshing...")
                creds.refresh(Request())
            else:
                print("Credentials are invalid, need to re-authenticate.")
        except Exception as e:
            print(f"Error loading token: {e}")
            creds = None
    else:
        print("No token file found, need to authenticate.")

    # If no valid credentials, or they are expired, re-authenticate
    if not creds or not creds.valid:
        print("Re-authenticating...")
        try:
            # Trigger the OAuth flow and request the user to authenticate
            flow = InstalledAppFlow.from_client_secrets_file('client_secret_1037860932259-d99kq40lr9g84sre2sjb0mn34df2cfi8.apps.googleusercontent.com.json', SCOPES)
            creds = flow.run_local_server(port=34801)
            print("Authentication successful.")
            
            # Save the new credentials for the next time
            with open('token.pickle', 'wb') as token:
                pickle.dump(creds, token)
            print("Credentials saved.")
        except Exception as e:
            print(f"Error during OAuth flow: {e}")
            return None
    
    service = build('docs', 'v1', credentials=creds)
    return service

# The function to fetch document details
def get_document_details(docs_service, document_id):
    try:
        # Make an API call to get the document
        document = docs_service.documents().get(documentId=document_id).execute()
        
        #Title
        print('TITLE: {}'.format(document['title']))

        # Content
        for content in document.get('body').get('content'):
            if 'paragraph' in content:
                for element in content['paragraph'].get('elements'):
                    print(element['textRun']['content'])

    except HttpError as error:
        print(f"API call error occurred: {error}")
        return None

#Saves document to .txt files
def save_to_computer(docs_service, document_id):
    
    ####################
    #SAVING TO COMPUTER#
    ####################

    # Make an API call to get the document
    document = docs_service.documents().get(documentId=document_id).execute()
    # Use os.path.expanduser to handle the '~' correctly
    directory = os.path.expanduser('/home/liam/Documents')  # Expands to the correct home directory path
    # Ensure the directory exists (create it if it doesn't)
    if not os.path.exists(directory):
        os.makedirs(directory)
    #makes .txt title file-friendly
    title = document['title']
    file_title = slugify(title)
    file_title += ".txt"
    #Assigns file to directory
    file_path = os.path.join(directory, file_title)
    # Open a local text file to write the content
    with open(file_path, 'w', encoding='utf-8') as f:
        # Iterate through the document content and write the text to the file
        for content in document.get('body').get('content'):
            if 'paragraph' in content:
                for element in content['paragraph'].get('elements'):
                    # Extract text content from the document and write it
                    if 'textRun' in element:
                        f.write(element['textRun']['content'])
    print("\nDocument content exported to {}".format(file_path))

    return file_path

#Write txt file to gdocs, formatless (bullet points are gross)
def update_gdoc(txt_file_path, document_id):
    try:
        #Runs authentication
        service = authenticate_gdocs()

        # Read the content of the .txt file
        with open(txt_file_path, 'r', encoding='utf-8') as file:
            text_content = file.read()

        # Get the document to find the end index
        document = service.documents().get(documentId=document_id).execute()
        content = document.get('body').get('content')
        end_index = content[-1].get('endIndex')

        # Prepare the request to update the document
        # Strategy: Delete content first, then insert new text in a separate batch
        # This ensures the operations don't interfere with each other

        # Step 1: Delete all existing content (except position 1 which is required)
        delete_request = [
            {
                'deleteContentRange': {
                    'range': {
                        'startIndex': 1,
                        'endIndex': end_index - 1
                    }
                }
            }
        ]

        service.documents().batchUpdate(
            documentId=document_id,
            body={'requests': delete_request}
        ).execute()

        print("\nExisting content deleted.")

        # Step 2: Insert new content in a separate request
        insert_request = [
            {
                'insertText': {
                    'location': {
                        'index': 1
                    },
                    'text': text_content
                }
            }
        ]

        result = service.documents().batchUpdate(
            documentId=document_id,
            body={'requests': insert_request}
        ).execute()

        print("Text inserted.")

        # Step 3: Remove any bullet point formatting from the inserted text
        # Get the updated document to find the new end index
        updated_document = service.documents().get(documentId=document_id).execute()
        updated_content = updated_document.get('body').get('content')

        # Build requests to clear bullet formatting from each paragraph
        clear_formatting_requests = []

        for content_item in updated_content:
            if 'paragraph' in content_item:
                paragraph = content_item['paragraph']
                start_idx = content_item.get('startIndex')
                end_idx = content_item.get('endIndex')

                # Skip if this is the last empty paragraph
                if start_idx is not None and end_idx is not None and end_idx > start_idx:
                    clear_formatting_requests.append({
                        'deleteParagraphBullets': {
                            'range': {
                                'startIndex': start_idx,
                                'endIndex': end_idx
                            }
                        }
                    })

        if clear_formatting_requests:
            service.documents().batchUpdate(
                documentId=document_id,
                body={'requests': clear_formatting_requests}
            ).execute()

        print(f"\nUpdated the Google Doc with the new text from {txt_file_path}.")
    except HttpError as err:
        print(f"An error occurred: {err}")
    except FileNotFoundError:
        print(f"Error: File not found at {txt_file_path}")


# Main execution
if __name__ == '__main__':
    # Authenticate and create the Google Docs service client
    docs_service = authenticate_gdocs()
    
    # If authentication failed, stop execution
    if not docs_service:
        print("Authentication failed, exiting...")
        exit()

    # Provide your Google Docs document ID here
    document_id = input("\nPASTE YOUR GDOC ID HERE:")

    ########################

 
    # Save document to .txt file
    file_path = save_to_computer(docs_service, document_id)

    #give user time to make edits
    wait = input("\nPress 'ENTER' when you're done editing (gdoc will update): ")

    #Write .txt file to google doc
    #txt_file_path = ("/home/liam/Documents/" + input("\nEnter the name of your .txt file: "))
    update_gdoc(file_path, document_id)

    #Potentially delete .txt file when done
    delete = input("\nDelete {}? (Y/N): ".format(file_path))
    if delete.lower() == 'y' or delete.lower() == 'yes':
        os.remove(file_path)